"""Manage explicitly trusted, signed data snapshots. Never executes corpus files."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import uuid

import snapshot_verify

ROOT = Path(__file__).resolve().parent
SCHEMA = 1
QUOTA = 2_000_000_000


def active_snapshot(store):
    path = store / 'state.sqlite3'
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)) as db:
        state = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='activation'").fetchone()
        row = db.execute('SELECT current FROM activation WHERE id=1').fetchone() if state else None
    if row and row[0]:
        snapshot = store / 'versions' / uuid.UUID(row[0]).hex
        if not (snapshot / 'personas').is_dir():
            raise ValueError('Active snapshot data is missing; use rollback.')
        return snapshot
    return None


def key(kind, path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

    if kind == 'private':
        value = serialization.load_pem_private_key(path.read_bytes(), password=None)
        if isinstance(value, Ed25519PrivateKey):
            return value
    else:
        value = serialization.load_pem_public_key(path.read_bytes())
        if isinstance(value, Ed25519PublicKey):
            return value
    raise ValueError('Expected an Ed25519 PEM key.')


def sign(archive, manifest, signature, private_key, version, quota=QUOTA):
    inventory = snapshot_verify.verify(archive, quota)
    data = json.dumps({
        'schema': SCHEMA, 'version': version, 'files': inventory['files'],
        'bytes': inventory['bytes'],
    }, sort_keys=True, ensure_ascii=False).encode('utf-8')
    signed = key('private', private_key).sign(data)
    if manifest.exists() or signature.exists():
        raise FileExistsError('Refusing to overwrite an existing manifest or signature.')
    with manifest.open('xb') as output:
        output.write(data)
    with signature.open('xb') as output:
        output.write(signed)


def validate_corpus(staging):
    import engine

    expected = {p.name for p in (ROOT / 'personas').iterdir() if p.is_dir()}
    corpus = staging / 'personas'
    actual = {p.name for p in corpus.iterdir() if p.is_dir()}
    if not expected.issubset(actual):
        raise ValueError('Snapshot does not contain every bundled persona.')
    words = engine.deny_words()
    for folder in corpus.iterdir():
        for filename in snapshot_verify.CAP:
            if not (folder / filename).is_file():
                raise ValueError(f'Incomplete persona: {folder.name}')
            if filename != 'queries.md':
                with (folder / filename).open(encoding='utf-8') as file:
                    if not file.read(1):
                        raise ValueError(f'Empty persona document: {folder.name}/{filename}')
                    while file.read(65536):
                        pass
    with closing(sqlite3.connect(staging / 'index.sqlite3')) as db:
        engine.index(db, words, corpus)
        indexed = {row[0] for row in db.execute("SELECT DISTINCT persona FROM fragments WHERE kind='topic'")}
        if actual != indexed:
            raise ValueError('A persona has no valid topics after validation.')


def check_signature(manifest, signature, public_key):
    from cryptography.exceptions import InvalidSignature

    with manifest.open('rb') as file:
        data = file.read(4_000_001)
    with signature.open('rb') as file:
        signed = file.read(65)
    if len(data) > 4_000_000 or len(signed) != 64:
        raise ValueError('Manifest or signature size is invalid.')
    try:
        key('public', public_key).verify(signed, data)
    except InvalidSignature as error:
        raise ValueError('Manifest signature does not match the trusted key.') from error
    metadata = json.loads(data)
    if metadata.get('schema') != SCHEMA or not isinstance(metadata.get('version'), str):
        raise ValueError('Unsupported snapshot manifest.')
    return metadata, hashlib.sha256(data).hexdigest()


def activate(archive, manifest, signature, public_key, store, quota=QUOTA):
    expected, fingerprint = check_signature(manifest, signature, public_key)
    if type(expected.get('bytes')) is not int or not 0 < expected['bytes'] <= quota:
        raise ValueError('Signed manifest exceeds the configured quota.')
    versions = store / 'versions'
    versions.mkdir(parents=True, exist_ok=True)
    # Reserve separate space for the derived SQLite index and its journal.
    if shutil.disk_usage(versions).free < expected['bytes'] * 3 + 64 * 1024**2:
        raise ValueError('Insufficient free space to stage and index the snapshot.')
    with tempfile.TemporaryDirectory(prefix='.stage-', dir=versions) as folder:
        staging = Path(folder)
        inventory = snapshot_verify.verify(archive, expected['bytes'], staging)
        if inventory['files'] != expected.get('files') or inventory['bytes'] != expected['bytes']:
            raise ValueError('Data ZIP does not match the signed manifest.')
        validate_corpus(staging)
        (staging / 'manifest.json').write_text(json.dumps(expected, ensure_ascii=False), encoding='utf-8')
        release = uuid.uuid4().hex
        with closing(sqlite3.connect(store / 'state.sqlite3', timeout=30)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS activation (id INTEGER PRIMARY KEY, current TEXT, previous TEXT)')
            old = db.execute('SELECT current FROM activation WHERE id=1').fetchone()
            staging.rename(versions / release)
            db.execute('INSERT OR REPLACE INTO activation VALUES (1, ?, ?)', (release, old[0] if old else None))
    return {'version': expected['version'], 'signature_verified': True, 'manifest_sha256': fingerprint, 'active': release}


def rollback(store):
    with closing(sqlite3.connect(store / 'state.sqlite3', timeout=30)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        current, previous = db.execute('SELECT current, previous FROM activation WHERE id=1').fetchone()
        if previous and not (store / 'versions' / uuid.UUID(previous).hex / 'personas').is_dir():
            raise ValueError('Previous snapshot data is missing.')
        db.execute('UPDATE activation SET current=?, previous=? WHERE id=1', (previous, current))
    return {'active': previous}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=Path(os.environ.get('SCHROEDINGER_DATA_DIR', ROOT)) / '.snapshots')
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('sign', 'activate'):
        cmd = commands.add_parser(name)
        for arg in ('archive', 'manifest', 'signature'):
            cmd.add_argument(arg, type=Path)
        cmd.add_argument('--key', type=Path, required=True)
        cmd.add_argument('--quota', type=int, default=QUOTA)
        if name == 'sign':
            cmd.add_argument('--version', required=True)
    commands.add_parser('status')
    commands.add_parser('rollback')
    args = parser.parse_args()
    if args.command == 'sign':
        sign(args.archive, args.manifest, args.signature, args.key, args.version, args.quota)
    elif args.command == 'activate':
        print(json.dumps(activate(args.archive, args.manifest, args.signature, args.key, args.store, args.quota)))
    elif args.command == 'rollback':
        print(json.dumps(rollback(args.store)))
    else:
        active = active_snapshot(args.store)
        print(json.dumps({'active': active.name if active else None}))


if __name__ == '__main__':
    main()
