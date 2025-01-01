"""Compile local Privacy Shield candidates; no system writes, no telemetry."""
import argparse
import json
import os
import re
import sys
import tempfile
import urllib.request
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from platform_support import detect_platform
from runtime_control import require_network_allowed
from shield_hosts import (
    DOMAIN_LIMIT,
    HEX,
    LIMIT,
    PROFILES,
    SYSTEM_HOSTS,
    digest,
    domain_name,
    json_bytes,
    plan,
    protected,
    validate_domains,
)

FEED_LIMIT = 8_000_000
SOURCES_LIMIT = 16
SINK_INPUTS = {'0.0.0.0', '127.0.0.1', '::', '::1'}
HAGEZI = 'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/wildcard/'


@dataclass(frozen=True)
class Source:
    url: str
    category: str
    minimum: int
    format: str = 'domains'
    license: str = 'GPL-3.0-only (HaGeZi published lists; do not relicense as project code)'
    license_url: str = 'https://github.com/hagezi/dns-blocklists/blob/main/LICENSE'


SOURCES = {
    'hagezi-light': Source(HAGEZI + 'light-onlydomains.txt', 'mixed commercial / tracking / ads', 10_000),
    'hagezi-pro-plus': Source(HAGEZI + 'pro.plus-onlydomains.txt', 'mixed commercial, aggressive', 60_000),
    'hagezi-ms': Source(HAGEZI + 'native.winoffice-onlydomains.txt', 'Microsoft / Office telemetry', 80),
    'hagezi-apple': Source(HAGEZI + 'native.apple-onlydomains.txt', 'Apple telemetry', 25),
    'hagezi-samsung': Source(HAGEZI + 'native.samsung-onlydomains.txt', 'Samsung telemetry', 45),
    'hagezi-xiaomi': Source(HAGEZI + 'native.xiaomi-onlydomains.txt', 'Xiaomi telemetry', 90),
    'hagezi-huawei': Source(HAGEZI + 'native.huawei-onlydomains.txt', 'Huawei telemetry', 35),
    'hagezi-threat-mini': Source(HAGEZI + 'tif.mini-onlydomains.txt', 'mixed threats / phishing', 25_000),
}
NATIVE = {'windows': ('hagezi-ms',), 'macos': ('hagezi-apple',),
          'android': ('hagezi-samsung', 'hagezi-xiaomi', 'hagezi-huawei')}


def selected_sources(profile, platform, extra=()):
    if profile not in PROFILES:
        raise ValueError('unknown profile')
    permitted = {'standard': ('hagezi-light',), 'strong': ('hagezi-light', *NATIVE.get(platform, ())),
                 'aggressive': ('hagezi-pro-plus', *NATIVE.get(platform, ())), 'custom': ()}[profile]
    result = (*permitted, *extra)
    if any(key not in SOURCES for key in result):
        raise ValueError('unknown source')
    if ('hagezi-pro-plus' in result and profile != 'aggressive') or (extra and profile not in ('custom', 'aggressive')):
        raise ValueError('additional categories need custom or aggressive profile; PRO++ needs aggressive')
    return list(dict.fromkeys(result))


def read_bounded(path, limit):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('input exceeds size limit')
    return data


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('unexpected upstream redirect; no alternate source contacted')


def fetch(source):
    # Only called with entries in SOURCES, not paths or URLs from untrusted input.
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(source.url, headers={'Accept': 'text/plain', 'User-Agent': 'SchroedingerShield'})
    require_network_allowed()
    with client.open(request, timeout=15) as reply:
        if reply.status != 200 or reply.headers.get_content_type() not in ('text/plain', 'application/octet-stream'):
            raise ValueError('source did not return plain text')
        raw = reply.read(FEED_LIMIT + 1)
        size = reply.headers.get('Content-Length')
        if len(raw) > FEED_LIMIT or (size is not None and int(size) != len(raw)):
            raise ValueError('invalid source size')
        return raw


def parse_feed(raw, *, kind='auto', exceptions=False):
    """Plain exact domains or hosts with a recognized local sink; never ABP/DNS syntax."""
    lines = raw.decode('utf-8-sig').splitlines()
    domains, stats, metadata, formats = set(), Counter(), {}, set()
    for i, line in enumerate(lines):
        if i < 40:
            match = re.fullmatch(r'# (Version|Last modified): ([ -~]{1,120})', line)
            if match:
                metadata[match[1]] = match[2]
        text = line.partition('#')[0].strip()
        if not text or text.startswith('!'):
            continue
        if text.startswith('[Adblock') or text.startswith(('||', '@@', '||*')) or '##' in line:
            stats['browser_rules_ignored'] += 1
            continue
        tokens = text.split()
        if len(tokens) == 1 and kind != 'hosts':
            mode, candidates = 'domains', tokens
        elif len(tokens) > 1 and tokens[0] in SINK_INPUTS and kind != 'domains' and not exceptions:
            mode, candidates = 'hosts', tokens[1:]
        else:
            stats['invalid_lines'] += 1
            continue
        for token in candidates:
            try:
                domains.add(domain_name(token))
                formats.add(mode)
            except ValueError:
                stats['invalid_names'] += 1
    if exceptions and stats:
        raise ValueError('allowlist must contain only exact valid domain names or comments')
    return domains, dict(stats), metadata, '+'.join(sorted(formats))


def compile_snapshot(profile, platform, *, local=(), allow=(), extra=(), allow_network=False, aggressive=False):
    if profile == 'aggressive' and not aggressive:
        raise ValueError('aggressive profile needs separate acknowledgement')
    if local and profile != 'custom':
        raise ValueError('local blocklists require custom profile')
    upstreams = selected_sources(profile, platform, extra)
    if upstreams and not allow_network:
        raise ValueError('no download without explicit --fetch acknowledgement')
    if len(upstreams) + len(local) > SOURCES_LIMIT or len(allow) > SOURCES_LIMIT:
        raise ValueError('too many sources')
    if not upstreams and not local:
        raise ValueError('pick a local file or explicitly consent to a public source')
    exclusions = set()
    for path in allow:
        result, _, _, _ = parse_feed(read_bounded(path, FEED_LIMIT), kind='domains', exceptions=True)
        exclusions.update(result)
    if len(exclusions) > DOMAIN_LIMIT:
        raise ValueError('too many exceptions')
    records, provenance = [], {}

    def ingest(name, raw, spec=None):
        domains, rejected, metadata, format_ = parse_feed(raw, kind=spec.format if spec else 'auto')
        if (not domains or rejected.get('browser_rules_ignored') or spec and
                (len(domains) < spec.minimum or not {'Version', 'Last modified'} <= metadata.keys())):
            raise ValueError(f'{name}: missing or implausible domain feed; no candidate replaced')
        for domain in domains:
            if domain not in exclusions and not protected(domain):
                provenance.setdefault(domain, []).append(name)
        if len(provenance) > DOMAIN_LIMIT:
            raise ValueError('merged feed exceeds rule count limit')
        records.append({'id': name, 'location': spec.url if spec else None,
                        'license': spec.license if spec else 'local input: license not asserted',
                        'license_url': spec.license_url if spec else None,
                        'category': spec.category if spec else 'local / unclassified',
                        'upstream_version': metadata.get('Version'),
                        'upstream_modified': metadata.get('Last modified'),
                        'format': format_, 'sha256': digest(raw), 'accepted_domain_names': len(domains),
                        'critical_or_local_names_removed': sum(protected(d) for d in domains),
                        'rejected': rejected})

    for name in upstreams:
        spec = SOURCES[name]
        ingest(name, fetch(spec), spec)
    for index, path in enumerate(local, 1):
        ingest(f'local-{index}', read_bounded(path, FEED_LIMIT))
    if not provenance:
        raise ValueError('all domains excluded; no candidate created')
    payload = {'schema': 1, 'profile': profile, 'platform': platform, 'sources': records,
               'allow': sorted(exclusions), 'domains': provenance}
    return {**payload, 'version': digest(json_bytes(payload)),
            'compiled_at': datetime.now(timezone.utc).isoformat()}


def load_snapshot(path):
    row = json.loads(read_bounded(path, LIMIT))
    fields = {'schema', 'profile', 'platform', 'sources', 'allow', 'domains', 'version', 'compiled_at'}
    if not isinstance(row, dict) or set(row) != fields or row['schema'] != 1 or row['profile'] not in PROFILES:
        raise ValueError('invalid snapshot format')
    payload = {key: value for key, value in row.items() if key not in ('version', 'compiled_at')}
    if row['version'] != digest(json_bytes(payload)):
        raise ValueError('snapshot checksum mismatch')
    if not isinstance(row['domains'], dict) or not row['domains']:
        raise ValueError('missing domain rules')
    domains = set(validate_domains(list(row['domains'])))
    exceptions = set(validate_domains(row['allow'], guard=False))
    if domains & exceptions:
        raise ValueError('snapshot ignores exceptions')
    if not isinstance(row['sources'], list) or not 1 <= len(row['sources']) <= SOURCES_LIMIT:
        raise ValueError('invalid snapshot sources')
    ids = set()
    for source in row['sources']:
        if (not isinstance(source, dict) or not isinstance(source.get('id'), str) or
                not isinstance(source.get('sha256'), str) or not HEX.fullmatch(source['sha256'])):
            raise ValueError('invalid source provenance')
        ids.add(source['id'])
    if any(not isinstance(names, list) or not names or any(not isinstance(x, str) or x not in ids for x in names)
           for names in row['domains'].values()):
        raise ValueError('missing domain provenance')
    return row


def snapshot_diff(candidate, previous=None):
    after, before = set(candidate['domains']), set(previous['domains']) if previous else set()
    return {'added': sorted(after - before), 'removed': sorted(before - after)}


def write_candidate(output, candidate):
    payload = json_bytes(candidate) + b'\n'
    if len(payload) > LIMIT:
        raise ValueError('snapshot exceeds size limit')
    # Publish a complete file exclusively. A short/disk-full write must never
    # leave a visible candidate or overwrite the previous known-good snapshot.
    output = Path(output)
    fd, stage = tempfile.mkstemp(prefix='.shield-pending-', dir=output.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == 'nt':
            os.rename(stage, output)  # Windows refuses to replace an existing target.
        else:
            os.link(stage, output)    # POSIX exclusive publication in the same directory.
    finally:
        Path(stage).unlink(missing_ok=True)


def dnsmasq_export(snapshot):
    """NXDOMAIN, subtree semantics. Preserve allowlisted and essential ancestors."""
    allowed = frozenset(snapshot['allow'])
    lines = ['# Schroedinger Shield candidate (dnsmasq, includes subdomains)',
             f"# Snapshot SHA-256: {snapshot['version']}", '# Check split DNS and allow rules before importing.']
    # A user exemption means an entire subtree for this adapter; never block
    # its ancestors either, so a private/split upstream need not be overridden.
    allow_ancestors = set()
    for name in allowed:
        labels = name.split('.')
        allow_ancestors.update('.'.join(labels[i:]) for i in range(len(labels)))

    for name in sorted(snapshot['domains']):
        labels = name.split('.')
        if (protected(name, subtree=True) or name in allow_ancestors or
                any('.'.join(labels[i:]) in allowed for i in range(len(labels)))):
            continue
        lines.append(f'address=/{name}/')
    if len(lines) == 3:
        raise ValueError('no eligible DNS export rules after subtree safeguards')
    return '\n'.join(lines) + '\n'


def hosts_for(platform):
    if platform in ('linux', 'macos'):
        return SYSTEM_HOSTS
    if platform == 'windows':
        import os
        root = os.environ.get('SystemRoot')
        if root and Path(root).is_absolute():
            return Path(root) / 'System32' / 'drivers' / 'etc' / 'hosts'
    return None


def preview(snapshot=None, *, remove=False, path=None):
    hostfile = path if path is not None else hosts_for(detect_platform()['platform'])
    if hostfile is None:
        raise ValueError('hosts preview not supported on this platform')
    result = plan(read_bounded(hostfile, LIMIT), None if remove else list(snapshot['domains']),
                  None if remove else snapshot['profile'])
    del result['content']
    return {'hosts_file': str(hostfile), **result}


def main(argv=None):
    tool = argparse.ArgumentParser(description=__doc__)
    actions = tool.add_subparsers(dest='operation', required=True)
    compile_ = actions.add_parser('compile', help='create a new, unapplied snapshot')
    compile_.add_argument('--profile', choices=PROFILES, required=True)
    compile_.add_argument('--platform', choices=('linux', 'windows', 'macos', 'android'),
                          default=detect_platform()['platform'])
    compile_.add_argument('--local', type=Path, action='append', default=[])
    compile_.add_argument('--allow', type=Path, action='append', default=[])
    compile_.add_argument('--source', choices=SOURCES, action='append', default=[])
    compile_.add_argument('--fetch', action='store_true')
    compile_.add_argument('--accept-aggressive', action='store_true')
    compile_.add_argument('--previous', type=Path)
    compile_.add_argument('--output', type=Path, required=True)
    actions.add_parser('sources', help='inspect the source catalog without contacting providers')
    for name in ('preview', 'request', 'dnsmasq', 'domains'):
        command = actions.add_parser(name)
        command.add_argument('snapshot', type=Path)
    actions.add_parser('preview-remove')
    args = tool.parse_args(argv)
    try:
        if args.operation == 'sources':
            result = {key: value.__dict__ for key, value in SOURCES.items()}
        elif args.operation == 'compile':
            previous = load_snapshot(args.previous) if args.previous else None
            candidate = compile_snapshot(args.profile, args.platform, local=args.local, allow=args.allow,
                                         extra=args.source, allow_network=args.fetch, aggressive=args.accept_aggressive)
            diff = snapshot_diff(candidate, previous)
            write_candidate(args.output, candidate)
            result = {'snapshot': str(args.output), 'version': candidate['version'],
                      'rules': len(candidate['domains']), 'applied': False,
                      'diff': diff if previous else {'added_count': len(diff['added']), 'removed_count': 0}}
        elif args.operation == 'preview-remove':
            result = preview(remove=True)
        else:
            row = load_snapshot(args.snapshot)
            if args.operation == 'dnsmasq':
                sys.stdout.write(dnsmasq_export(row))
                return
            if args.operation == 'domains':
                sys.stdout.write('\n'.join(sorted(row['domains'])) + '\n')
                return
            if args.operation == 'request':
                result = {'profile': row['profile'], 'domains': sorted(row['domains'])}
            else:
                result = preview(row)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, RecursionError) as exc:
        tool.exit(2, f'Shield: {exc}\n')


if __name__ == '__main__':
    main()
