"""Offline release scan. Prints findings by rule and path; never prints matches."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
from zipfile import ZipFile, is_zipfile

DENIED = {'.git', 'vps.env', 'codex_masterprompt.md', 'weekly_hermes.md', '.maintenance', '.snapshots'}
SUSPECT_SUFFIXES = {'.pem', '.key', '.p12', '.pfx', '.sqlite3', '.log', '.jks', '.keystore'}
LIMIT = 250_000_000
RULES = {
    'private-key': rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----',
    'token': rb'(?:gh[pousr]_[A-Za-z0-9]{28,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{15,})',
    'local-private-path': rb'(?:/home/[A-Za-z0-9_-]+/(?:Documents|Downloads|\.config|\.ssh)/|/mnt/Volum[e]/|[A-Za-z]:\\Users\\[^\\\r\n]+\\)',
    'url-credentials': rb'https?://[^\s/@:]+:[^\s/@]+@[^\s/]+',
}
ASSIGNMENT = rb'(?im)\b(?:password|api[_-]?key|token|secret)\s*[:=]\s*["\']([A-Za-z0-9+_/=-]{22,})["\']'


def safe_name(name):
    parts = PurePosixPath(name.replace('\\', '/')).parts
    return (bool(parts) and not any(part in ('/', '..') or ':' in part for part in parts)
            and not any(part.lower() in DENIED or part.lower().startswith('.env') and part != '.env.example' for part in parts)
            and not any(PurePosixPath(part).suffix.lower() in SUSPECT_SUFFIXES for part in parts))


def public_certificate_bundle(name, data):
    return (
        name.endswith('/assets/chaquopy/cacert.pem')
        and bool(re.findall(rb'-----BEGIN CERTIFICATE-----', data))
        and set(re.findall(rb'-----BEGIN ([A-Z ]+)-----', data)) == {b'CERTIFICATE'}
    )


def entropy(value):
    return -sum((count / len(value)) * math.log2(count / len(value)) for count in Counter(value).values())


def inspect(root, scanner_input=None):
    findings = []
    remaining = LIMIT

    def examine(name, data, depth):
        nonlocal remaining
        remaining -= len(data)
        if remaining < 0:
            raise ValueError('Expanded release exceeds local audit quota.')
        for rule, pattern in RULES.items():
            if re.search(pattern, data):
                findings.append({'rule': rule, 'path': name})
        if any(entropy(match) > 3.8 for match in re.findall(ASSIGNMENT, data)):
            findings.append({'rule': 'assigned-entropy', 'path': name})
        if name.lower().endswith('.png') and data.startswith(b'\x89PNG\r\n\x1a\n'):
            offset = 8
            while offset + 12 <= len(data):
                count = int.from_bytes(data[offset:offset + 4], 'big')
                chunk = data[offset + 4:offset + 8]
                if chunk in {b'tEXt', b'zTXt', b'iTXt', b'eXIf'}:
                    findings.append({'rule': 'embedded-image-metadata', 'path': name})
                offset += count + 12
                if chunk == b'IEND':
                    break
        if data.startswith(b'PK\x03\x04') and depth < 3:
            from io import BytesIO

            with ZipFile(BytesIO(data)) as archive:
                if len(archive.infolist()) > 12000:
                    raise ValueError('Archive entry count exceeded.')
                for entry in archive.infolist():
                    nested = f'{name}!/{entry.filename}'
                    if not entry.is_dir():
                        if entry.file_size > remaining:
                            raise ValueError('Archive entry exceeds audit quota.')
                        payload = archive.read(entry)
                        if (not safe_name(entry.filename) and not public_certificate_bundle(nested, payload)
                                or stat.S_ISLNK(entry.external_attr >> 16)):
                            findings.append({'rule': 'archive-member', 'path': nested})
                            continue
                        if scanner_input is not None:
                            # Scanner copy uses numeric names, never attacker-supplied paths.
                            with tempfile.NamedTemporaryFile(dir=scanner_input, delete=False) as copy:
                                copy.write(payload)
                        examine(nested, payload, depth + 1)
                    elif not safe_name(entry.filename):
                        findings.append({'rule': 'archive-directory', 'path': nested})
        elif data.startswith(b'PK\x03\x04') and depth >= 3:
            findings.append({'rule': 'archive-depth', 'path': name})

    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not safe_name(name):
            findings.append({'rule': 'filesystem-entry', 'path': name})
        elif path.is_file():
            if path.stat().st_size > remaining:
                raise ValueError('File exceeds audit quota.')
            examine(name, path.read_bytes(), 0)
    return findings


def vendor(cmd):
    try:
        # Even scanner diagnostic output can contain credential material.
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        return 'pass' if result.returncode == 0 else f'fail:{result.returncode}'
    except FileNotFoundError:
        return 'missing'
    except subprocess.TimeoutExpired:
        return 'timeout'


def audit(source, installers):
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        source_scan = folder / 'source'
        shutil.copytree(source, source_scan, symlinks=True, ignore=shutil.ignore_patterns('.git'))
        unpacked = folder / 'installers'
        unpacked.mkdir()
        errors = []
        for installer in installers:
            destination = unpacked / installer.name
            destination.mkdir()
            if installer.suffix == '.deb':
                cmd = ['dpkg-deb', '-x', str(installer), str(destination)]
            elif installer.suffix == '.exe':
                cmd = ['7z', 'x', '-y', f'-o{destination}', str(installer)]
            elif is_zipfile(installer):
                shutil.copy2(installer, destination / installer.name)
                continue
            else:
                errors.append({'rule': 'unhandled-installer', 'path': installer.name})
                continue
            if vendor(cmd) != 'pass':
                errors.append({'rule': 'installer-unpack', 'path': installer.name})
        extra = folder / 'expanded'
        extra.mkdir()
        rules = errors + inspect(source_scan, extra) + inspect(unpacked, extra)
        results = {
            'custom_rules_archive_metadata': 'pass' if not rules else 'fail',
            'gitleaks': vendor(['gitleaks', 'dir', '--no-banner', '--redact=100',
                               '--max-decode-depth=2', str(folder)]),
            'trufflehog': vendor(['trufflehog', 'filesystem', '--no-verification', '--no-update',
                                  '--fail', '--fail-on-scan-errors', '--filter-entropy=3.0', str(folder)]),
            'trivy_secret': vendor(['trivy', 'fs', '--scanners', 'secret', '--offline-scan',
                                    '--skip-version-check', '--exit-code', '1', str(folder)]),
        }
        if (source / '.git').is_dir():
            results['public_git_history'] = vendor(
                ['gitleaks', 'git', '--no-banner', '--redact=100', str(source)]
            )
        else:
            results['public_git_history'] = 'missing'
        return {'checks': results, 'masked_findings': rules, 'publish_authorized': False,
                'status': 'pass' if all(result == 'pass' for result in results.values()) else 'blocked'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('installers', type=Path, nargs='*')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = audit(args.source, args.installers)
    body = json.dumps(report, indent=2) + '\n'
    if args.report:
        args.report.write_text(body, encoding='utf-8')
    else:
        print(body, end='')
    raise SystemExit(0 if report['status'] == 'pass' else 1)


if __name__ == '__main__':
    main()
