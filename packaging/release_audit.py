"""Offline release audit. Redacts diagnostic values; unknown package formats fail closed."""
import argparse
import base64
import binascii
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile, is_zipfile

DENIED = {'.git', 'gittoken.env', 'vps.env', 'vps2.env', 'codex_masterprompt.md', 'weekly_hermes.md',
          'hermes-auftrag.txt', 'custom_personas', '.source-cache', '.maintenance', '.snapshots',
          '.shield', 'shield-evidence', 'agents.md', 'worker.sqlite3', 'consent.json'}
SUFFIXES = {'.pem', '.key', '.p12', '.pfx', '.sqlite3', '.log', '.jks', '.keystore', '.env'}
LIMIT = 550_000_000
RULES = {
    'private-key': rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----\r?\n[A-Za-z0-9+/=\r\n]{32,}',
    'token': rb'(?:gh[pousr]_[A-Za-z0-9]{28,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{15,})',
    'local-private-path': rb'(?:/home/[A-Za-z0-9_-]+/(?:Documents|Downloads|\.config|\.ssh)/|/mnt/Volum[e]/)',
    'url-credentials': rb'https?://[^\s/@:]+:[^\s/@]+@[^\s/]+',
}
ASSIGNMENT = rb'(?im)\b(?:password|api[_-]?key|token|secret)\s*[:=]\s*["\']([A-Za-z0-9+_/=-]{22,})["\']'


def clean_path(name):
    out = name.encode('utf-8', 'replace')
    for pat in RULES.values():
        out = re.sub(pat, b'[MASKED]', out)
    return out.decode('utf-8', 'replace')


ALLOWED_HIDDEN = {'.gitignore', '.dockerignore', '.env.example', '.diricon', '.github'}
PUBLIC_KEY_NAMES = {'persona_publisher.pem', 'publisher.pem'}
RESERVED = re.compile(r'(?i)^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])$')


def safe_name(name):
    parts = (name[:-1] if name.endswith('/') else name).split('/')
    for part in parts:
        folded = part.casefold()
        if (not part or part in ('.', '..') or part.endswith((' ', '.')) or re.search(r'[\\:*?"<>|\x00-\x1f\x7f]', part)
                or folded in DENIED or (folded.startswith('.') and folded not in ALLOWED_HIDDEN)
                or RESERVED.fullmatch(part.split('.', 1)[0])
                or (PurePosixPath(part).suffix.lower() in SUFFIXES and folded not in PUBLIC_KEY_NAMES)):
            return False
    return True


def cert_bundle(name, data):
    return (name.endswith('/assets/chaquopy/cacert.pem')
            and set(re.findall(rb'-----BEGIN ([A-Z ]+)-----', data)) == {b'CERTIFICATE'})


def public_verification_key(data):
    lines = data.splitlines()
    if len(lines) != 3 or lines[0] != b'-----BEGIN PUBLIC KEY-----' or lines[-1] != b'-----END PUBLIC KEY-----':
        return False
    try:
        raw = base64.b64decode(lines[1], validate=True)
    except binascii.Error:
        return False
    return len(raw) == 44 and raw.startswith(bytes.fromhex('302a300506032b6570032100'))


def entropy(value):
    return -sum((count / len(value)) * math.log2(count / len(value)) for count in Counter(value).values())


def signature_rules(data):
    # Windows PE resources commonly contain ASCII in UTF-16. Scan both byte
    # orders; never return the matching value or a printable string dump.
    candidates = [data]
    if b'\x00' in data:
        for variant in (rb'(?:[\x20-\x7e]\x00){12,}', rb'(?:\x00[\x20-\x7e]){12,}'):
            for m in re.finditer(variant, data):
                candidates.append(m[0].replace(b'\x00', b''))
    for rule, pattern in RULES.items():
        if any(re.search(pattern, c) for c in candidates):
            yield rule
    if any(entropy(match) > 3.8 for c in candidates for match in re.findall(ASSIGNMENT, c)):
        yield 'assigned-entropy'


def inspect(root, scanner_input=None):
    findings = []
    remaining = LIMIT

    def finding(rule, name):
        findings.append({'rule': rule, 'path': clean_path(name)})

    def member(container, name, data, depth):
        path = f'{container}!/{name}'
        if not safe_name(name) and not cert_bundle(path, data):
            finding('archive-member', path)
            return
        if scanner_input is not None:
            with tempfile.NamedTemporaryFile(dir=scanner_input, delete=False) as copy:
                copy.write(data)
        examine(path, data, depth + 1)

    def examine(name, data, depth):
        nonlocal remaining
        remaining -= len(data)
        if remaining < 0:
            raise ValueError('Expanded release exceeds local audit quota.')
        if name.rsplit('/', 1)[-1].casefold() in PUBLIC_KEY_NAMES and not public_verification_key(data):
            finding('unexpected-nonpublic-key-bytes', name)
        for rule in signature_rules(data):
            finding(rule, name)
        if name.lower().endswith('.png') and data.startswith(b'\x89PNG\r\n\x1a\n'):
            off = 8
            while off + 12 <= len(data):
                chunk = data[off + 4:off + 8]
                if chunk in {b'tEXt', b'zTXt', b'iTXt', b'eXIf'}:
                    finding('embedded-image-metadata', name)
                off += int.from_bytes(data[off:off + 4], 'big') + 12
                if chunk == b'IEND':
                    break
        is_zip = data.startswith((b'PK\x03\x04', b'PK\x05\x06'))
        is_tar = data[257:262] == b'ustar' or name.lower().endswith(('.tar', '.tar.gz', '.tgz', '.tar.xz'))
        if (is_zip or is_tar) and depth >= 5:
            finding('archive-depth', name)
        elif is_zip:
            with ZipFile(BytesIO(data)) as archive:
                seen = set()
                if len(archive.infolist()) > 18000:
                    raise ValueError('Archive entry count exceeded.')
                for entry in archive.infolist():
                    folded = entry.filename.rstrip('/').casefold()
                    if (folded in seen or entry.filename != entry.orig_filename or entry.flag_bits & 1
                            or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                        finding('archive-duplicate-or-link', f'{name}!/{entry.filename}')
                        continue
                    seen.add(folded)
                    if entry.is_dir():
                        if not safe_name(entry.filename):
                            finding('archive-directory', f'{name}!/{entry.filename}')
                        continue
                    if entry.file_size > remaining:
                        raise ValueError('Member exceeds audit quota.')
                    member(name, entry.filename, archive.read(entry), depth)
        elif is_tar:
            with tarfile.open(fileobj=BytesIO(data), mode='r:*') as archive:
                for i, entry in enumerate(archive):
                    if i >= 30000 or entry.size > remaining:
                        raise ValueError('Tar exceeds audit quota.')
                    if entry.isdir() and entry.name in ('.', './'):
                        continue
                    if not safe_name(entry.name) or not (entry.isfile() or entry.isdir()):
                        finding('tar-unsupported-entry', f'{name}!/{entry.name}')
                    elif entry.isfile():
                        with archive.extractfile(entry) as stream:
                            member(name, entry.name, stream.read(), depth)
        elif name.lower().endswith(('.zip', '.apk', '.jar', '.imy')):
            finding('opaque-archive', name)

    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not safe_name(name):
            finding('filesystem-entry', name)
        elif path.is_file():
            if path.stat().st_size > remaining:
                raise ValueError('File exceeds audit quota.')
            examine(name, path.read_bytes(), 0)
        elif not path.is_dir():
            finding('non-regular-entry', name)
    return findings


def vendor(cmd):
    try:
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
        return 'pass' if result.returncode == 0 else f'fail:{result.returncode}'
    except FileNotFoundError:
        return 'missing'
    except subprocess.TimeoutExpired:
        return 'timeout'


def expand(installer, dst, scratch):
    flags = shutil.which('7zz') or shutil.which('7z') or '7z'
    suffix = installer.suffix.lower()
    with installer.open('rb') as stream:
        header = stream.read(16)
    if suffix in ('.zip', '.apk'):
        if not header.startswith(b'PK\x03\x04') or not is_zipfile(installer):
            return False
        shutil.copyfile(installer, dst / installer.name)
        return True
    if installer.name == 'PERSONA_SCHEMA.json':
        data = installer.read_bytes()
        schema = json.loads(data)
        if not isinstance(schema, dict) or schema.get('type') != 'object' or not isinstance(schema.get('properties'), dict):
            return False
        (dst / installer.name).write_bytes(data)
        return True
    if installer.name.endswith(('.tar', '.tar.gz', '.tgz', '.tar.xz')):
        shutil.copyfile(installer, dst / installer.name)
        return True
    if (suffix == '.deb' and not header.startswith(b'!<arch>\n')
            or suffix == '.exe' and not header.startswith(b'MZ')
            or suffix == '.appimage' and (not header.startswith(b'\x7fELF') or header[8:11] != b'AI\x02')):
        return False
    if suffix == '.deb':
        return (vendor(['dpkg-deb', '-x', str(installer), str(dst / 'payload')]) == 'pass'
                and vendor(['dpkg-deb', '-e', str(installer), str(dst / 'control')]) == 'pass')
    if suffix == '.appimage':
        with installer.open('rb') as file:
            prefix = file.read(4_000_000)
        for match in re.finditer(rb'hsqs', prefix):
            off = match.start()
            if prefix[off+28:off+32] == b'\x04\x00\x00\x00':
                return vendor(['unsquashfs', '-o', str(off), '-d', str(dst / 'payload'), str(installer)]) == 'pass'
        return False
    if suffix == '.dmg' and platform.system() == 'Darwin':
        mount = scratch / 'dmg-mount'
        if vendor(['hdiutil', 'attach', '-nobrowse', '-readonly', '-mountpoint', str(mount), str(installer)]) != 'pass':
            return False
        okay = True
        try:
            for path in mount.iterdir():
                if path.name == 'Applications' and path.is_symlink() and path.readlink() == Path('/Applications'):
                    continue
                if path.suffix != '.app' or not path.is_dir() or path.is_symlink():
                    if path.name not in {'.fseventsd', '.DS_Store', '.Trashes'}:
                        okay = False
                    continue
                shutil.copytree(path, dst / path.name, symlinks=True)
        finally:
            okay = vendor(['hdiutil', 'detach', str(mount)]) == 'pass' and okay
        return okay and any(dst.iterdir())
    if suffix in ('.exe', '.dmg'):
        if vendor([flags, 'x', '-y', f'-o{dst}', str(installer)]) != 'pass':
            return False
        alias = dst / 'Applications'
        if suffix == '.dmg' and alias.is_symlink():
            # 7-Zip rewrites absolute symlinks during extraction. Validate the
            # original APFS/HFS entry rather than allowing all extracted links.
            listing = subprocess.run([flags, 'l', '-slt', '-ba', str(installer), 'Applications'],
                                     capture_output=True, text=True, encoding='utf-8', timeout=30)
            if listing.returncode != 0:
                return False
            records = [dict(line.split(' = ', 1) for line in block.splitlines() if ' = ' in line)
                       for block in re.split(r'\r?\n\r?\n', listing.stdout)]
            entries = [r for r in records if r.get('Path') == 'Applications']
            if len(entries) != 1 or entries[0].get('Symbolic Link') != '/Applications':
                return False
            alias.unlink()  # Scratch extraction only; original image remains untouched.
        return any(dst.iterdir())
    return False


def audit(source, installers, *, structural_only=False):
    from build import allowed_paths
    source = source.resolve()
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        source_scan = folder / 'source'
        for path in allowed_paths(source):
            dst = source_scan / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, dst)
        unpacked, extra = folder / 'installers', folder / 'expanded'
        unpacked.mkdir()
        extra.mkdir()
        findings = []
        for index, installer in enumerate(installers):
            dst = unpacked / str(index)
            dst.mkdir()
            if (not safe_name(installer.name) or installer.is_symlink() or not installer.is_file()
                    or installer.stat().st_size > LIMIT or not expand(installer.resolve(), dst, folder)):
                findings.append({'rule': 'installer-unpack', 'path': clean_path(installer.name)})
            elif installer.suffix.lower() not in {'.zip', '.apk'}:
                for rule in signature_rules(installer.read_bytes()):
                    findings.append({'rule': 'binary-envelope-' + rule, 'path': clean_path(installer.name)})
        findings += inspect(source_scan, None if structural_only else extra)
        findings += inspect(unpacked, None if structural_only else extra)
        checks = {'structural_nested_manifest': 'fail' if findings else 'pass'}
        if not structural_only:
            checks.update({
                'gitleaks': vendor(['gitleaks', 'dir', '--no-banner', '--redact=100', '--ignore-gitleaks-allow',
                                   '--max-decode-depth=2', str(folder)]),
                'trufflehog': vendor(['trufflehog', 'filesystem', '--no-verification', '--no-update', '--fail',
                                      '--fail-on-scan-errors', '--filter-entropy=3.0', str(folder)]),
                'trivy_secret': vendor(['trivy', 'fs', '--scanners', 'secret', '--offline-scan', '--disable-telemetry',
                                        '--skip-version-check', '--exit-code', '1', str(folder)]),
                'transferred_head_history': vendor(['gitleaks', 'git', '--no-banner', '--redact=100',
                                                       '--ignore-gitleaks-allow', '--log-opts=HEAD', str(source)]),
            })
        return {'checks': checks, 'artifacts': [clean_path(p.name) for p in installers],
                'masked_findings': findings, 'structural_only': structural_only,
                'status': 'pass' if set(checks.values()) == {'pass'} else 'blocked'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('installers', type=Path, nargs='*')
    p.add_argument('--report', type=Path)
    p.add_argument('--structural-only', action='store_true', help='Runner-side gate; not the local multi-scanner audit')
    a = p.parse_args()
    try:
        report = audit(a.source, a.installers, structural_only=a.structural_only)
    except (OSError, ValueError, tarfile.TarError) as error:
        p.exit(1, f'Audit could not complete: {type(error).__name__}\n')
    result = json.dumps(report, indent=2) + '\n'
    if a.report:
        a.report.write_text(result, encoding='utf-8')
    else:
        print(result, end='')
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
