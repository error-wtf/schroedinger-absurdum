"""Backup or restore a released, inactive public persona corpus (not administrative state)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

FILES = {'bio.md': 10_000_000, 'stories.md': 200_000_000, 'queries.md': 1_000_000_000}


def collect(corpus, destination=None):
    if corpus.is_symlink() or not corpus.is_dir():
        raise ValueError('Expected a real public corpus directory.')
    result = {}
    total = 0
    for folder in sorted(corpus.iterdir()):
        if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', folder.name):
            raise ValueError('Unexpected public corpus entry.')
        if {p.name for p in folder.iterdir()} != FILES.keys():
            raise ValueError('Only the three released documents per persona may be backed up.')
        for name, limit in sorted(FILES.items()):
            file = folder / name
            if file.is_symlink() or not file.is_file() or file.stat().st_size > limit:
                raise ValueError('Invalid public document.')
            digest = hashlib.sha256()
            size = 0
            with file.open('rb') as source:
                for block in iter(lambda: source.read(65536), b''):
                    size += len(block)
                    total += len(block)
                    if size > limit or total > 2_000_000_000:
                        raise ValueError('Corpus quota exceeded.')
                    digest.update(block)
            result[f'{folder.name}/{name}'] = {'sha256': digest.hexdigest(), 'bytes': size}
            if destination:
                target = destination / folder.name / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, target)
    if not result:
        raise ValueError('Public corpus is empty.')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('destination', type=Path)
    p.add_argument('--restore', action='store_true')
    a = p.parse_args()
    source, dst = a.source, a.destination
    if source.is_symlink() or dst.exists() or dst.is_symlink() or source.resolve() in dst.resolve().parents:
        p.error('Choose an existing real source and a new destination outside it.')
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        stage = Path(tmp) / 'validated'
        stage.mkdir()
        if a.restore:
            manifest = source / 'manifest.json'
            if manifest.is_symlink() or manifest.stat().st_size > 4_000_000:
                p.error('Invalid backup manifest.')
            expected = json.loads(manifest.read_text(encoding='utf-8'))
            if collect(source / 'personas', stage) != expected or collect(stage) != expected:
                p.error('Backup checksum mismatch.')
        else:
            expected = collect(source, stage / 'personas')
            if collect(stage / 'personas') != expected:
                p.error('Backup read-back checksum mismatch.')
            (stage / 'manifest.json').write_text(json.dumps(expected, sort_keys=True), encoding='utf-8')
        if dst.exists():
            p.error('Destination already exists.')
        stage.rename(dst)
    print(json.dumps({'operation': 'restore' if a.restore else 'backup', 'files_verified': len(expected)}))


if __name__ == '__main__':
    main()
