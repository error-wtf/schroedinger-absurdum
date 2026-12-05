"""Package an explicitly selected data-only catalog. This tool cannot upload or activate anything."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
from persona_sources import validate_persona
import snapshot_catalog as catalog
import snapshot_updates as updates
import snapshot_verify

STARTER = ('BASS', 'BIRK', 'BLEISTIFTFABRIKANT', 'DATAGHOST', 'GRAUGNOM', 'REGENWURM',
           'ROBOTER_SCHALLPLATTEN', 'RUMPELWICHT')


def assemble(source, version, destination, kind, *, names=None, private_key=None, public_key=None):
    updates.version_key(version)
    if kind not in ('starter', 'full', 'community') or bool(private_key) != bool(public_key):
        raise ValueError('Kind or signing key pair invalid.')
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Refusing to overwrite an existing version.')
    if not source.is_dir() or source.is_symlink():
        raise ValueError('Invalid persona source directory.')
    selected = tuple(sorted(catalog.persona_id(name) for name in (names if names is not None else (p.name for p in source.iterdir()))))
    if not selected or len({name.casefold() for name in selected}) != len(selected):
        raise ValueError('Empty or ambiguous persona set.')
    words = engine.deny_words(ROOT)
    with tempfile.TemporaryDirectory(prefix='.snapshot-stage-', dir=destination.parent) as temp:
        work = Path(temp)
        payload = work / 'version'
        (payload / 'personas').mkdir(parents=True)
        archive = payload / catalog.VERSION_FILES['archive']
        with ZipFile(archive, 'x', compression=ZIP_DEFLATED, compresslevel=9) as output:
            for name in selected:
                folder = source / name
                validate_persona(folder, words, doc_limit=512_000)
                copy = payload / 'personas' / name
                copy.mkdir()
                for document in sorted(catalog.DOCUMENTS):
                    data = catalog.read(folder / document, 512_000)
                    (copy / document).write_bytes(data)
                    info = ZipInfo(f'personas/{name}/{document}', (2025, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    output.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
        catalog.regular(archive, catalog.MAX_ARCHIVE)
        expected = snapshot_verify.verify(archive)
        manifest = payload / catalog.VERSION_FILES['manifest']
        signature = payload / catalog.VERSION_FILES['signature']
        if private_key is not None and public_key is not None:
            updates.sign(archive, manifest, signature, private_key, version)
            updates.check_signature(manifest, signature, public_key)
            shutil.copyfile(public_key, payload / catalog.VERSION_FILES['key'])
        else:
            manifest.write_text(json.dumps({'schema': 1, 'version': version, 'files': expected['files'],
                                            'bytes': expected['bytes']}, sort_keys=True), encoding='utf-8')
        parsed = catalog.snapshot_manifest(catalog.read(manifest))
        if parsed['files'] != expected['files']:
            raise ValueError('Manifest and generated ZIP differ.')
        updates.check_files(payload, parsed['files'])
        shutil.copyfile(ROOT / 'public-release' / 'LICENSE', payload / 'LICENSE')
        updates.sync_tree(payload)
        payload.rename(destination)
        updates.sync_directory(destination.parent)
    return {'version': version, 'kind': kind, 'personas': len(selected),
            'stories': catalog.count_stories(destination / 'personas', selected),
            'zip_bytes': archive_bytes(destination), 'signed': bool(private_key)}


def archive_bytes(destination):
    return (destination / catalog.VERSION_FILES['archive']).stat().st_size


def bootstrap(destination, private_key, public_key):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('Refusing to overwrite a catalog.')
    with tempfile.TemporaryDirectory(prefix='.catalog-', dir=destination.parent) as tmp:
        staging = Path(tmp) / 'catalog'
        staging.mkdir()
        results = []
        for ver, kind, names in (('1.0.0', 'starter', STARTER), ('1.1.0', 'full', None)):
            results.append(assemble(ROOT / 'personas', ver, staging / ver, kind, names=names,
                                    private_key=private_key, public_key=public_key))
        (staging / 'catalog.json').write_text(json.dumps({'schema': 1, 'latest': '1.1.0',
            'versions': {r['version']: r['kind'] for r in results}}, sort_keys=True) + '\n', encoding='utf-8')
        catalog.ReleaseCatalog(staging, public_key)
        updates.sync_tree(staging)
        staging.rename(destination)
        updates.sync_directory(destination.parent)
    return results


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination', type=Path)
    p.add_argument('--private-key', type=Path)
    p.add_argument('--public-key', type=Path)
    p.add_argument('--source', type=Path)
    p.add_argument('--version')
    args = p.parse_args()
    if args.source and args.version:
        print(json.dumps(assemble(args.source, args.version, args.destination, 'community',
                                  private_key=args.private_key, public_key=args.public_key)))
    elif args.source or args.version:
        p.error('Specify --source and --version together.')
    else:
        print(json.dumps(bootstrap(args.destination, args.private_key, args.public_key)))
