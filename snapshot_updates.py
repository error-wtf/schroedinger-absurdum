"""Verify and atomically activate data-only Ed25519 full or delta snapshots."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import tempfile
import uuid

import snapshot_verify

ROOT = Path(__file__).resolve().parent
SCHEMA = 2
QUOTA = 2_000_000_000
BASELINE = '0.8.0'
ROUTE = re.compile(r'personas/([A-Za-z0-9_-]{1,80})/(bio|stories|queries)\.md\Z')
HEX = re.compile(r'[0-9a-f]{64}\Z')


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}', value):
        raise ValueError('Snapshot version must be canonical MAJOR.MINOR.PATCH.')
    return tuple(map(int, value.split('.')))


def active_snapshot(store):
    path = store / 'state.sqlite3'
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)) as db:
        table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='activation'").fetchone()
        row = db.execute('SELECT current FROM activation WHERE id=1').fetchone() if table else None
    if row and row[0]:
        folder = store / 'versions' / uuid.UUID(row[0]).hex
        if not (folder / 'personas').is_dir():
            raise ValueError('Active snapshot data is missing; use rollback.')
        return folder
    return None


def key(kind, path):
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    with path.open('rb') as file:
        data = file.read(4097)
    if len(data) > 4096:
        raise ValueError('Oversized key file.')
    if kind == 'private':
        value = s.load_pem_private_key(data, password=None)
        if isinstance(value, Ed25519PrivateKey):
            return value
    else:
        value = s.load_pem_public_key(data)
        if isinstance(value, Ed25519PublicKey):
            return value
    raise ValueError('Expected an Ed25519 PEM key.')


def publisher(public):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return hashlib.sha256(public.public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_bytes(mapping):
    return sum(entry['bytes'] for entry in mapping.values())


def inventory(mapping):
    if not isinstance(mapping, dict) or not 1 <= len(mapping) <= 10000:
        raise ValueError('Invalid signed file inventory.')
    folded = set()
    for path, entry in mapping.items():
        route = ROUTE.fullmatch(path)
        if not route or path.casefold() in folded or not isinstance(entry, dict) or set(entry) != {'bytes', 'sha256'}:
            raise ValueError('Invalid or duplicate signed file path.')
        size, digest = entry['bytes'], entry['sha256']
        if (type(size) is not int or not 0 < size <= snapshot_verify.CAP[route[2] + '.md']
                or not isinstance(digest, str) or not HEX.fullmatch(digest)):
            raise ValueError('Invalid signed file size or SHA-256.')
        folded.add(path.casefold())


def decode(data):
    def unique(pairs):
        value = dict(pairs)
        if len(pairs) != len(value):
            raise ValueError('Duplicate manifest property.')
        return value
    m = json.loads(data, object_pairs_hook=unique)
    if not isinstance(m, dict) or not {'schema', 'version', 'files', 'bytes'} <= m.keys():
        raise ValueError('Invalid snapshot manifest.')
    version_key(m['version'])
    inventory(m['files'])
    if type(m['bytes']) is not int or m['bytes'] != file_bytes(m['files']):
        raise ValueError('Incorrect signed byte count.')
    if m['schema'] == 1:
        return m  # Legacy metadata may be read, but not used as a new delta base.
    if m['schema'] != SCHEMA or set(m) != {'schema', 'version', 'files', 'bytes', 'publisher', 'base', 'payload'}:
        raise ValueError('Unsupported snapshot manifest.')
    if not isinstance(m['publisher'], str) or not HEX.fullmatch(m['publisher']):
        raise ValueError('Invalid publisher fingerprint.')
    inventory(m['payload'])
    if any(entry != m['files'].get(path) for path, entry in m['payload'].items()):
        raise ValueError('Payload differs from signed target files.')
    base = m['base']
    if base is None:
        if m['payload'] != m['files']:
            raise ValueError('Full snapshot is incomplete.')
    elif (not isinstance(base, dict) or set(base) != {'version', 'sha256'}
          or not isinstance(base['sha256'], str) or not HEX.fullmatch(base['sha256'])
          or version_key(base['version']) >= version_key(m['version'])):
        raise ValueError('Invalid delta base or target version.')
    return m


def metadata(path):
    with path.open('rb') as file:
        data = file.read(4_000_001)
    if len(data) > 4_000_000:
        raise ValueError('Oversized snapshot manifest.')
    return data


def verify_signature(manifest, signature, public):
    from cryptography.exceptions import InvalidSignature
    data = metadata(manifest)
    with signature.open('rb') as file:
        signed = file.read(65)
    if len(signed) != 64:
        raise ValueError('Invalid signature size.')
    try:
        public.verify(signed, data)
    except InvalidSignature as error:
        raise ValueError('Manifest signature does not match the trusted key.') from error
    m = decode(data)
    if m['schema'] == SCHEMA and m['publisher'] != publisher(public):
        raise ValueError('Signed publisher does not match the trusted key.')
    return m, data


def check_signature(manifest, signature, public_key):
    m, data = verify_signature(manifest, signature, key('public', public_key))
    return m, sha(data)


def sign(archive, manifest, signature, private_key, version, quota=QUOTA, *,
         base_manifest=None, base_signature=None, remove=()):
    private = key('private', private_key)
    payload = snapshot_verify.verify(archive, quota)['files']
    files, base = payload, None
    if base_manifest is not None and base_signature is not None:
        old, old_data = verify_signature(base_manifest, base_signature, private.public_key())
        if old['schema'] != SCHEMA:
            raise ValueError('Delta requires a signed v2 base.')
        if set(remove) - old['files'].keys() or set(remove) & payload.keys():
            raise ValueError('Removed paths must exist only in the base.')
        files = {path: entry for path, entry in old['files'].items() if path not in remove}
        files.update(payload)
        base = {'version': old['version'], 'sha256': sha(old_data)}
    elif base_manifest is not None or base_signature is not None or remove:
        raise ValueError('Delta signing requires a base manifest and signature.')
    data = json.dumps({'schema': SCHEMA, 'version': version, 'files': files, 'bytes': file_bytes(files),
                       'base': base, 'payload': payload, 'publisher': publisher(private.public_key())},
                      sort_keys=True, separators=(',', ':')).encode('utf-8')
    decode(data)
    if len(data) > 4_000_000 or file_bytes(files) > quota:
        raise ValueError('Snapshot exceeds signing quota.')
    if manifest.exists() or signature.exists() or manifest.resolve() == signature.resolve():
        raise FileExistsError('Refusing to overwrite an existing manifest or signature.')
    with manifest.open('xb') as output:
        output.write(data)
    with signature.open('xb') as output:
        output.write(private.sign(data))


def validate_corpus(folder):
    import engine
    corpus = folder / 'personas'
    shipped = {p.name for p in (ROOT / 'personas').iterdir() if p.is_dir()}
    actual = {p.name for p in corpus.iterdir()}
    if not shipped <= actual:
        raise ValueError('Snapshot does not contain every bundled persona.')
    for persona in corpus.iterdir():
        for name in snapshot_verify.CAP:
            with (persona / name).open(encoding='utf-8') as file:
                if not file.read(1):
                    raise ValueError('Empty persona document.')
                while file.read(65536):
                    pass
    with closing(sqlite3.connect(':memory:')) as db:
        engine.index(db, engine.deny_words(), corpus)
        if actual != {row[0] for row in db.execute("SELECT DISTINCT persona FROM fragments WHERE kind='topic'")}:
            raise ValueError('A persona has no valid topics after validation.')


def check_files(folder, expected):
    actual = set()
    if (folder / 'personas').is_symlink():
        raise ValueError('Snapshot has an unexpected link.')
    for path in (folder / 'personas').rglob('*'):
        if path.is_symlink():
            raise ValueError('Snapshot has an unexpected link.')
        if path.is_dir():
            continue
        name = path.relative_to(folder).as_posix()
        entry = expected.get(name)
        if not entry or not path.is_file() or path.stat().st_size != entry['bytes']:
            raise ValueError('Snapshot file size or path does not match signed inventory.')
        digest, seen = hashlib.sha256(), 0
        with path.open('rb') as file:
            for block in iter(lambda: file.read(65536), b''):
                seen += len(block)
                if seen > entry['bytes']:
                    raise ValueError('Snapshot file exceeded its signed size.')
                digest.update(block)
        if seen != entry['bytes'] or digest.hexdigest() != entry['sha256']:
            raise ValueError('Snapshot file hash mismatch.')
        actual.add(name)
    if actual != expected.keys():
        raise ValueError('Snapshot is missing signed files.')


def sync_directory(path):
    if os.name == 'posix':
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def sync_tree(root):
    for path in sorted(root.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir():
            sync_directory(path)
        else:
            with path.open('r+b') as file:
                os.fsync(file.fileno())
    sync_directory(root)


def stored(db, folder):
    data = metadata(folder / 'manifest.json')
    m = decode(data)
    if m['schema'] == SCHEMA:
        receipt = db.execute('SELECT digest FROM verified WHERE release=?', (folder.name,)).fetchone()
        if not receipt or receipt[0] != sha(data):
            raise ValueError('Stored manifest hash mismatch.')
    return m, sha(data)


def activate(archive, manifest, signature, public_key, store, quota=QUOTA):
    m, data = verify_signature(manifest, signature, key('public', public_key))
    fingerprint = sha(data)
    if m['schema'] != SCHEMA or not 0 < m['bytes'] <= quota:
        raise ValueError('A v2 manifest within quota is required for activation.')
    versions = store / 'versions'
    versions.mkdir(parents=True, exist_ok=True)
    # The base check, staging and activation are serialized; a reader can still see the previous commit.
    with closing(sqlite3.connect(store / 'state.sqlite3', timeout=30)) as db, db:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS activation (id INTEGER PRIMARY KEY, current TEXT, previous TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS verified (release TEXT PRIMARY KEY, digest TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS trust (id INTEGER PRIMARY KEY, publisher TEXT NOT NULL)')
        row = db.execute('SELECT current FROM activation WHERE id=1').fetchone()
        current = row[0] if row else None
        pinned = db.execute('SELECT publisher FROM trust WHERE id=1').fetchone()
        if pinned and pinned[0] != m['publisher']:
            raise ValueError('Publisher is not the pinned trusted key.')
        prior = versions / uuid.UUID(current).hex if current else None
        old, old_hash = stored(db, prior) if prior else ({'version': BASELINE, 'files': {}}, None)
        before = old['version']
        if old_hash == fingerprint and prior is not None:
            if snapshot_verify.verify(archive, file_bytes(m['payload']))['files'] != m['payload']:
                raise ValueError('Data ZIP does not match the signed manifest.')
            check_files(prior, m['files'])
            return {'version': before, 'signature_verified': True, 'manifest_sha256': fingerprint,
                    'active': current, 'changed': False}
        if version_key(m['version']) <= version_key(before):
            raise ValueError('Target version must be newer than the active version.')
        base = m['base']
        if base and (prior is None or old.get('schema') != SCHEMA or base != {'version': before, 'sha256': old_hash}):
            raise ValueError('Delta base version or manifest hash does not match the active snapshot.')
        if shutil.disk_usage(versions).free < m['bytes'] * 2 + 8 * 1024**2:
            raise ValueError('Insufficient free space to safely stage the snapshot.')
        with tempfile.TemporaryDirectory(prefix='.stage-', dir=versions) as name:
            staging = Path(name)
            if snapshot_verify.verify(archive, file_bytes(m['payload']), staging)['files'] != m['payload']:
                raise ValueError('Data ZIP does not match the signed manifest.')
            if base and prior is not None:
                check_files(prior, old['files'])
                for name, info in m['files'].items():
                    if name in m['payload']:
                        continue
                    if info != old['files'].get(name):
                        raise ValueError('Delta omits a changed target file.')
                    parts = PurePosixPath(name).parts
                    target = staging.joinpath(*parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(prior.joinpath(*parts), target)
            check_files(staging, m['files'])
            validate_corpus(staging)
            (staging / 'manifest.json').write_bytes(data)
            sync_tree(staging)
            release = uuid.uuid4().hex
            staging.rename(versions / release)
            sync_directory(versions)
            sync_directory(store)
            db.execute('INSERT INTO verified VALUES (?, ?)', (release, fingerprint))
            db.execute('INSERT OR IGNORE INTO trust VALUES (1, ?)', (m['publisher'],))
            db.execute('INSERT OR REPLACE INTO activation VALUES (1, ?, ?)', (release, current))
    return {'version': m['version'], 'signature_verified': True, 'manifest_sha256': fingerprint,
            'active': release, 'changed': True}


def rollback(store):
    with closing(sqlite3.connect(store / 'state.sqlite3', timeout=30)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT current, previous FROM activation WHERE id=1').fetchone()
        if not row:
            raise ValueError('No previous snapshot.')
        current, previous = row
        if previous:
            folder = store / 'versions' / uuid.UUID(previous).hex
            check_files(folder, stored(db, folder)[0]['files'])
        db.execute('UPDATE activation SET current=?, previous=? WHERE id=1', (previous, current))
    return {'active': previous}


def main():
    import engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=engine.DATA_ROOT / '.snapshots')
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('sign', 'activate'):
        cmd = commands.add_parser(name)
        for arg in ('archive', 'manifest', 'signature'):
            cmd.add_argument(arg, type=Path)
        cmd.add_argument('--key', type=Path, required=True)
        cmd.add_argument('--quota', type=int, default=QUOTA)
        if name == 'sign':
            cmd.add_argument('--version', required=True)
            cmd.add_argument('--base-manifest', type=Path)
            cmd.add_argument('--base-signature', type=Path)
            cmd.add_argument('--remove', action='append', default=[])
    commands.add_parser('status')
    commands.add_parser('rollback')
    args = parser.parse_args()
    try:
        if args.command == 'sign':
            sign(args.archive, args.manifest, args.signature, args.key, args.version, args.quota,
                 base_manifest=args.base_manifest, base_signature=args.base_signature, remove=args.remove)
        elif args.command == 'activate':
            print(json.dumps(activate(args.archive, args.manifest, args.signature, args.key, args.store, args.quota)))
        elif args.command == 'rollback':
            print(json.dumps(rollback(args.store)))
        else:
            active = active_snapshot(args.store)
            print(json.dumps({'active': active.name if active else None}))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f'Snapshot operation refused: {error}\n')


if __name__ == '__main__':
    main()
