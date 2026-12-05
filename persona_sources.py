"""Manage local custom personas and explicitly configured source references."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

import engine


def studio(root, persona, bio, story, topic, *, replace=False):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', persona):
        raise ValueError('Persona-ID: 1–48 Buchstaben, Ziffern, Bindestriche oder Unterstriche.')
    originals = {path.name.casefold() for path in (engine.ROOT / 'personas').iterdir()}
    if persona.casefold() in originals:
        raise ValueError('Diese Persona-ID ist für den mitgelieferten Korpus reserviert.')
    if not 1 <= len(bio) <= 12000 or not 1 <= len(story) <= 12000:
        raise ValueError('Bio und Story benötigen jeweils 1–12000 Zeichen.')
    if not 1 <= len(topic) <= 240 or any(c in topic for c in '|\r\n') or engine.blocked(topic, engine.deny_words()):
        raise ValueError('Das lokale Suchfragment ist ungültig.')
    folder = root / 'custom_personas' / persona.upper()
    folder.parent.mkdir(parents=True, exist_ok=True)
    if folder.exists() and not replace:
        raise FileExistsError('Die Persona ist bereits vorhanden.')
    if folder.is_symlink() or any((folder / name).is_symlink() for name in ('bio.md', 'stories.md', 'queries.md')):
        raise ValueError('Verknüpfungen werden im Persona Studio nicht überschrieben.')
    if replace:
        folder.mkdir(exist_ok=True)
        for name, value in documents(bio, story, topic).items():
            with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=folder, delete=False) as file:
                file.write(value)
            Path(file.name).replace(folder / name)
    else:
        with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
            temporary = Path(temp)
            for name, value in documents(bio, story, topic).items():
                (temporary / name).write_text(value, encoding='utf-8')
            temporary.rename(folder)
    return folder


def documents(bio, story, topic):
    return {'bio.md': bio + '\n', 'stories.md': story + '\n',
            'queries.md': f'|section|kind|value|\n|---|---|---|\n|studio|topic|{topic}|\n'}


def registry(root, name=None, location=None, priority=50, enabled=True):
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / 'sources.sqlite3', timeout=30)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS sources (name TEXT PRIMARY KEY, location TEXT, priority INTEGER, enabled INTEGER)')
        if name is not None:
            url = urlsplit(location)
            if (not re.fullmatch(r'[A-Za-z0-9_-]{1,48}', name) or not 0 <= priority <= 100
                    or url.scheme != 'https' or not url.hostname or url.username or url.password or url.fragment):
                raise ValueError('Use a name, an HTTPS endpoint without embedded credentials, and priority 0–100.')
            db.execute('INSERT OR REPLACE INTO sources VALUES (?,?,?,?)',
                       (name, location, priority, int(enabled)))
        return [{'name': name, 'location': location, 'priority': priority, 'enabled': bool(enabled)}
                for name, location, priority, enabled in db.execute(
                    'SELECT name, location, priority, enabled FROM sources ORDER BY priority DESC, name')]


def export(root, archive):
    from snapshot_verify import verify

    source = root / 'custom_personas'
    folders = [folder for folder in source.iterdir() if folder.is_dir() and not folder.is_symlink()]
    if not folders:
        raise ValueError('Keine eigenen Personas zum Export vorhanden.')
    with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as output:
        for folder in sorted(folders):
            for name in ('bio.md', 'stories.md', 'queries.md'):
                file = folder / name
                if file.is_symlink():
                    raise ValueError('Symbolic links cannot be exported.')
                output.write(file, f'personas/{folder.name}/{name}')
    return verify(archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, default=engine.DATA_ROOT)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list')
    add = commands.add_parser('source')
    add.add_argument('name')
    add.add_argument('url')
    add.add_argument('--priority', type=int, default=50)
    add.add_argument('--disabled', action='store_true')
    write = commands.add_parser('edit')
    write.add_argument('id')
    write.add_argument('--bio', type=Path, required=True)
    write.add_argument('--story', type=Path, required=True)
    write.add_argument('--topic', required=True)
    write.add_argument('--replace', action='store_true')
    expose = commands.add_parser('export')
    expose.add_argument('archive', type=Path)
    args = parser.parse_args()
    if args.command == 'list':
        result = registry(args.data_root)
    elif args.command == 'source':
        result = registry(args.data_root, args.name, args.url, args.priority, not args.disabled)
    elif args.command == 'export':
        result = export(args.data_root, args.archive)
    else:
        result = {'persona': studio(args.data_root, args.id,
                                     args.bio.read_text(encoding='utf-8'), args.story.read_text(encoding='utf-8'),
                                     args.topic, replace=args.replace).name, 'index_refresh': 'engine.py reindex'}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
