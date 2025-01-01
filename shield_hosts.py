"""Standalone Linux hosts helper. Run only a trusted, root-owned copy with python3 -I."""
import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
from pathlib import Path
from uuid import uuid4

BEGIN = b'# BEGIN SCHROEDINGER ABSURDUM'
END = b'# END SCHROEDINGER ABSURDUM'
COMMENT = b'# Managed telemetry and tracking blocklist'
SINKS = ('0.0.0.0', '::')
PROFILES = ('standard', 'strong', 'aggressive', 'custom')
LIMIT = 48_000_000
DOMAIN_LIMIT = 400_000
SYSTEM_HOSTS = Path('/etc/hosts')
BACKUPS = Path('/var/lib/schroedinger-shield')
LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z', re.ASCII)
HEX = re.compile(r'[a-f0-9]{64}\Z')
# Deliberately conservative; not a comprehensive enumeration. The allowlist
# and operator's application/regression checks remain necessary.
PROTECTED = frozenset('''localhost local localdomain internal lan home.arpa arpa
    windowsupdate.com update.microsoft.com updates.microsoft.com ntservicepack.microsoft.com
    delivery.mp.microsoft.com dl.delivery.mp.microsoft.com ctldl.windowsupdate.com
    definitionupdates.microsoft.com time.windows.com login.microsoftonline.com
    swscan.apple.com swdist.apple.com swdownload.apple.com swcdn.apple.com
    swquery.apple.com appldnld.apple.com mesu.apple.com gdmf.apple.com updates.cdn-apple.com
    xp.apple.com time.apple.com ocsp.apple.com ocsp2.apple.com valid.apple.com
    security.debian.org debian.org archive.ubuntu.com security.ubuntu.com
    dl.google.com update.googleapis.com play.googleapis.com android.clients.google.com
    pool.ntp.org letsencrypt.org pki.goog sectigo.com digicert.com globalsign.com'''.split())


def digest(value):
    return hashlib.sha256(value).hexdigest()


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')


def domain_name(raw, *, single=False):
    """Strict LDH and lossless stdlib IDNA subset; never map ß to an ASCII alias."""
    if not isinstance(raw, str) or not raw or len(raw) > 254:
        raise ValueError('invalid domain')
    if raw.endswith('.'):
        raw = raw[:-1]
    labels = raw.split('.')
    if (len(labels) < 2 and not single) or (not single and not any(c.isalpha() for c in labels[-1])):
        raise ValueError('invalid domain')
    out = []
    try:
        for original in labels:
            label = unicodedata.normalize('NFC', original.lower())
            ace = label.encode('idna').decode('ascii')
            if not LABEL.fullmatch(ace) or (ace[2:4] == '--' and not ace.startswith('xn--')):
                raise ValueError('invalid domain label')
            if (not label.isascii() or ace.startswith('xn--')):
                decoded = ace.encode('ascii').decode('idna')
                if (decoded.encode('idna').decode('ascii') != ace or
                        not label.isascii() and decoded != label):
                    raise ValueError('non-canonical IDNA label')
            out.append(ace)
    except UnicodeError as exc:
        raise ValueError('unsupported IDNA label') from exc
    name = '.'.join(out)
    if len(name) > 253:
        raise ValueError('domain too long')
    return name


def under(domain, suffix):
    return domain == suffix or domain.endswith('.' + suffix)


def protected(domain, *, subtree=False):
    if any(re.match(r'^(?:ocsp|crl)\d*(?:-|$)', part) for part in domain.split('.')):
        return True
    return any(under(domain, name) or (subtree and under(name, domain)) for name in PROTECTED)


def validate_domains(domains, *, guard=True):
    if not isinstance(domains, (list, tuple)) or len(domains) > DOMAIN_LIMIT:
        raise ValueError('invalid rule count')
    result = set()
    for d in domains:
        if domain_name(d) != d or (guard and protected(d)):
            raise ValueError('non-canonical or protected rule')
        result.add(d)
    if len(result) != len(domains):
        raise ValueError('duplicate rules')
    return sorted(result)


def render(domains, profile, prefix_hash, eol):
    rows = [BEGIN, COMMENT, b'# Version: ' + digest(json_bytes(domains)).encode(),
            b'# Profile: ' + profile.encode(), b'# Prefix-SHA256: ' + prefix_hash.encode()]
    rows += [(ip + ' ' + domain).encode('ascii') for domain in domains for ip in SINKS]
    return eol.join([*rows, END, b''])


def split_managed(content):
    if not isinstance(content, bytes) or len(content) > LIMIT or b'\x00' in content:
        raise ValueError('unsupported hosts file')
    # Split on LF only; reject other physical line separators as ambiguous.
    if b'\r' in content.replace(b'\r\n', b''):
        raise ValueError('unsupported hosts line endings')
    raw_lines = content.splitlines(keepends=True)
    lines = [line.rstrip(b'\r\n') for line in raw_lines]
    positions = [i for i, line in enumerate(lines) if line.lstrip(b'\xef\xbb\xbf \t').startswith((BEGIN, END))]
    if not positions:
        return content, b'', [], None
    if len(positions) != 2 or [lines[i] for i in positions] != [BEGIN, END]:
        raise ValueError('ambiguous SCHROEDINGER markers; no changes made')
    start, stop = positions
    part = lines[start:stop+1]
    try:
        if len(part) < 8 or not part[3].startswith(b'# Profile: ') or not part[4].startswith(b'# Prefix-SHA256: '):
            raise ValueError('invalid section header')
        profile = part[3][11:].decode('ascii')
        prefix_hash = part[4][17:].decode('ascii')
        if profile not in PROFILES or (prefix_hash != '-' and not HEX.fullmatch(prefix_hash)):
            raise ValueError('invalid section metadata')
        old = validate_domains([line.split(b' ', 1)[1].decode('ascii') for line in part[5:-1:2]], guard=False)
        eol = b'\r\n' if raw_lines[start].endswith(b'\r\n') else b'\n'
        if b''.join(raw_lines[start:stop+1]) != render(old, profile, prefix_hash, eol):
            raise ValueError('modified section')
    except (ValueError, IndexError) as exc:
        raise ValueError('invalid managed section; review manually') from exc
    prefix, suffix = b''.join(raw_lines[:start]), b''.join(raw_lines[stop+1:])
    if not suffix and prefix.endswith(eol) and digest(prefix[:-len(eol)]) == prefix_hash:
        prefix = prefix[:-len(eol)]
    return prefix, suffix, old, profile


def foreign_names(content):
    names = set()
    for line in content.splitlines():
        tokens = line.partition(b'#')[0].lstrip(b'\xef\xbb\xbf').split()
        if len(tokens) < 2:
            continue
        try:
            ipaddress.ip_address(tokens[0].decode('ascii'))
        except ValueError:
            continue
        for token in tokens[1:]:
            try:
                names.add(domain_name(token.decode('utf-8'), single=True))
            except ValueError:
                # Preserve all bytes. A non-UTF8 foreign hostname cannot be
                # canonicalized as a candidate; ASCII names still match.
                continue
    return names


def plan(current, domains, profile):
    prefix, suffix, old, old_profile = split_managed(current)
    shadowed, new = [], []
    output = prefix + suffix
    if domains is not None:
        if profile not in PROFILES:
            raise ValueError('invalid profile')
        requested = set(validate_domains(domains))
        foreign = foreign_names(prefix + b'\n' + suffix)
        shadowed = sorted(requested & foreign)
        new = sorted(requested - foreign)
        if not new:
            raise ValueError('no eligible domains; use explicit remove to disable')
        eol = b'\r\n' if b'\r\n' in current else b'\n'
        sep = eol if prefix and not prefix.endswith(b'\n') else b''
        output = prefix + sep + render(new, profile, digest(prefix) if sep else '-', eol) + suffix
    if len(output) > LIMIT:
        raise ValueError('result exceeds hosts size limit')
    version = digest(json_bytes(new)) if new else None
    approval = digest(json_bytes(['hosts-v1', digest(current), digest(output), profile]))
    return {'operation': 'remove' if domains is None else 'apply', 'content': output,
            'approval': approval, 'version': version, 'previous_profile': old_profile,
            'profile': profile, 'added': sorted(set(new) - set(old)),
            'removed': sorted(set(old) - set(new)), 'shadowed': shadowed,
            'rules': len(new), 'blocked_connections': None, 'dns_configuration_changed': False}


def _attrs(fd):
    return {key: os.getxattr(fd, key) for key in os.listxattr(fd)}


def _read_live(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        st = os.fstat(fd)
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > LIMIT or
                st.st_uid != os.geteuid() or st.st_mode & 0o7022):
            raise ValueError('hosts must be a regular, privately writable file owned by the helper user')
        data = stream.read(LIMIT + 1)
        attrs = _attrs(fd)
        after = os.fstat(fd)
        key = (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_size)
        if key != (after.st_dev, after.st_ino, after.st_mtime_ns, after.st_ctime_ns, after.st_size):
            raise ValueError('hosts changed during read')
        return st, key, data, attrs


def _private_backup(folder, content):
    folder.mkdir(mode=0o700, exist_ok=True)
    st = folder.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid() or st.st_mode & 0o077:
        raise ValueError('unsafe backup directory')
    backup = folder / ('hosts-' + uuid4().hex + '.bak')
    fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return backup


def commit(hosts, backups, domains, profile, approval):
    """One locked byte-preserving transaction. CLI pins the only writable system path."""
    import fcntl

    directory = os.open(hosts.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        st, key, old, attrs = _read_live(hosts)
        result = plan(old, domains, profile)
        if not HEX.fullmatch(approval) or not hmac.compare_digest(approval, result['approval']):
            raise ValueError('approval invalid or stale; preview the current file again')
        output = result.pop('content')
        if old == output:
            return {**result, 'changed': False, 'backup': None}
        backup = _private_backup(backups, old)
        fd, tmp = tempfile.mkstemp(prefix='.schroedinger-hosts-', dir=hosts.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(output)
                stream.flush()
                if (os.fstat(fd).st_uid, os.fstat(fd).st_gid) != (st.st_uid, st.st_gid):
                    os.fchown(fd, st.st_uid, st.st_gid)
                os.fchmod(fd, stat.S_IMODE(st.st_mode))
                for name in _attrs(fd).keys() - attrs.keys():
                    os.removexattr(fd, name)
                for name, value in attrs.items():
                    if _attrs(fd).get(name) != value:
                        os.setxattr(fd, name, value)
                check = os.fstat(fd)
                if (_attrs(fd) != attrs or (check.st_uid, check.st_gid, check.st_mode) !=
                        (st.st_uid, st.st_gid, st.st_mode)):
                    raise ValueError('could not preserve hosts file metadata')
                os.fsync(fd)
            if _read_live(hosts)[1:3] != (key, old):
                raise ValueError('hosts changed after approval; nothing replaced')
            os.replace(tmp, hosts)
            try:
                os.fsync(directory)
                if _read_live(hosts)[2:] != (output, attrs):
                    raise ValueError('post-write verification mismatch')
            except (OSError, ValueError) as exc:
                raise ValueError(f'hosts replaced but not verified; private recovery backup: {backup}') from exc
        finally:
            Path(tmp).unlink(missing_ok=True)
        return {**result, 'changed': True, 'backup': str(backup)}
    finally:
        os.close(directory)


def root_owned(path):
    for item in (path, *path.parents):
        st = item.lstat()
        if stat.S_ISLNK(st.st_mode) or st.st_uid != 0 or st.st_mode & 0o022:
            raise ValueError('privileged helper and target parents must be root-owned and not group/world writable')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('apply', 'remove'))
    parser.add_argument('--approve', required=True, help='digest from the matching unprivileged preview')
    parser.add_argument('--accept-sinkhole-risk', action='store_true',
                        help='acknowledge that 0.0.0.0 and :: may reach local listeners')
    parser.add_argument('--accept-aggressive', action='store_true')
    args = parser.parse_args()
    try:
        if (sys.platform != 'linux' or hasattr(sys, 'getandroidapilevel') or
                not sys.flags.isolated or os.geteuid() != 0):
            raise ValueError('live changes require the Linux helper, root and python3 -I')
        root_owned(Path(os.path.abspath(__file__)))
        root_owned(SYSTEM_HOSTS.parent)
        root_owned(BACKUPS.parent)
        domains, profile = None, None
        if args.operation == 'apply':
            if not args.accept_sinkhole_risk:
                raise ValueError('explicit sinkhole risk acknowledgement required; consider NXDOMAIN DNS instead')
            raw = sys.stdin.buffer.read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise ValueError('request too large')
            request = json.loads(raw)
            if not isinstance(request, dict) or set(request) != {'profile', 'domains'}:
                raise ValueError('invalid request')
            domains, profile = request['domains'], request['profile']
            if profile not in PROFILES or not isinstance(domains, list) or not domains:
                raise ValueError('invalid profile or empty rules')
            if profile == 'aggressive' and not args.accept_aggressive:
                raise ValueError('separate aggressive-profile acknowledgement required')
        print(json.dumps(commit(SYSTEM_HOSTS, BACKUPS, domains, profile, args.approve), ensure_ascii=False))
    except (ValueError, OSError, RecursionError) as exc:
        parser.exit(2, f'Shield: {exc}\n')


if __name__ == '__main__':
    main()
