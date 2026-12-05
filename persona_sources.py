"""Local Persona Studio and explicit, read-only federated catalog refresh."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import uuid
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

import engine
import snapshot_verify

ID = re.compile(r'[A-Za-z0-9_-]{1,48}\Z')
WINDOWS_RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'{p}{i}' for p in ('COM', 'LPT') for i in range(1, 10))}
IMPORT_QUOTA = 8_000_000


def name_for(value):
    if not isinstance(value, str) or not ID.fullmatch(value) or value.upper() in WINDOWS_RESERVED:
        raise ValueError('Persona-ID: 1–48 Buchstaben, Ziffern, Bindestriche oder Unterstriche.')
    return value.upper()


def check_local_id(value, resource_root):
    name = name_for(value)
    if any(p.name.casefold() == name.casefold() for p in (resource_root / 'personas').iterdir()):
        raise ValueError('Diese Persona-ID ist für den mitgelieferten Korpus reserviert.')
    return name


def documents(bio, story, topic):
    return {'bio.md': bio.strip() + '\n', 'stories.md': story.strip() + '\n',
            'queries.md': f'|section|kind|value|\n|---|---|---|\n|studio|topic|{topic.strip()}|\n'}


@contextmanager
def edit_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    source = root / 'custom_personas'
    if source.is_symlink():
        raise ValueError('Der Ordner für eigene Personas darf kein Symlink sein.')
    with closing(sqlite3.connect(root / 'catalog-admin.sqlite3', timeout=30)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        source.mkdir(exist_ok=True)
        yield source


def studio(root, persona, bio, story, topic, *, replace=False, resource_root=engine.ROOT):
    name = check_local_id(persona, resource_root)
    if not all(1 <= len(text.strip()) <= 12000 and '\0' not in text for text in (bio, story)):
        raise ValueError('Bio und Story benötigen jeweils 1–12000 Zeichen.')
    if not 1 <= len(topic.strip()) <= 240 or any(c in topic for c in '|\r\n\0') or engine.blocked(topic, engine.deny_words(resource_root)):
        raise ValueError('Das lokale Suchfragment ist ungültig.')
    with edit_lock(root) as source:
        existing = [p for p in source.iterdir() if p.name.casefold() == name.casefold()]
        if len(existing) > 1:
            raise ValueError('Mehrere eigene Personas haben dieselbe ID.')
        folder = existing[0] if existing else source / name
        if existing and not replace:
            raise FileExistsError('Die Persona ist bereits vorhanden.')
        if replace and not existing:
            raise FileNotFoundError('Keine vorhandene Persona mit dieser ID.')
        if folder.is_symlink() or any((folder / f).is_symlink() for f in snapshot_verify.CAP):
            raise ValueError('Verknüpfungen werden im Persona Studio nicht überschrieben.')
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            staging = Path(tmp) / 'persona'
            staging.mkdir()
            for filename, text in documents(bio, story, topic).items():
                with (staging / filename).open('w', encoding='utf-8', newline='\n') as out:
                    out.write(text)
            if replace:
                # Query replacement is last; readers always see either one complete topic file or the other.
                for filename in ('bio.md', 'stories.md', 'queries.md'):
                    (staging / filename).replace(folder / filename)
            else:
                staging.rename(folder)
        return folder


def read_studio(root, persona):
    source = root / 'custom_personas'
    name = name_for(persona)
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Keine eigene Persona vorhanden.')
    found = [p for p in source.iterdir() if p.name.casefold() == name.casefold()]
    if len(found) != 1:
        raise ValueError('Keine eindeutige eigene Persona mit dieser ID.')
    folder = found[0]
    if folder.is_symlink() or any((folder / f).is_symlink() for f in snapshot_verify.CAP):
        raise ValueError('Symlinks sind im Persona Studio nicht zugelassen.')
    query = next((value for _, kind, value in engine.rows(folder / 'queries.md') if kind == 'topic'), '')
    return ((folder / 'bio.md').read_text(encoding='utf-8').strip(),
            (folder / 'stories.md').read_text(encoding='utf-8').strip(), query)


def validate_persona(folder, words, *, doc_limit=64_000):
    if not folder.is_dir() or folder.is_symlink() or {p.name for p in folder.iterdir()} != set(snapshot_verify.CAP):
        raise ValueError('Eine Persona benötigt genau bio.md, stories.md und queries.md.')
    for fname in snapshot_verify.CAP:
        path = folder / fname
        if path.is_symlink() or not path.is_file() or not 1 <= path.stat().st_size <= doc_limit:
            raise ValueError('Ungültige Persona-Datei oder Größenlimit erreicht.')
        text = path.read_text(encoding='utf-8')
        if not text.strip() or '\0' in text:
            raise ValueError('Leeres oder ungültiges Persona-Dokument.')
    rows = list(engine.rows(folder / 'queries.md'))
    if not any(row[1] == 'topic' for row in rows) or any(
        kind not in ('topic', 'modifier') or not 0 < len(value) <= 240 or engine.blocked(value, words)
        for _, kind, value in rows
    ):
        raise ValueError('Persona hat keine gültigen Suchfragmente.')


def import_archive(root, archive, *, resource_root=engine.ROOT):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staging = Path(tmp)
        snapshot_verify.verify(archive, IMPORT_QUOTA, staging)
        candidates = sorted((staging / 'personas').iterdir())
        names = [check_local_id(p.name, resource_root) for p in candidates]
        if len(names) != len(set(names)):
            raise ValueError('Mehrdeutige IDs im Import.')
        for p in candidates:
            validate_persona(p, engine.deny_words(resource_root))
        with edit_lock(root) as source:
            if {p.name.casefold() for p in source.iterdir()} & {n.casefold() for n in names}:
                raise FileExistsError('Der Import würde eine vorhandene Persona überschreiben.')
            for p, name in zip(candidates, names):
                p.rename(source / name)
    return names


def export(root, archive, *, resource_root=engine.ROOT):
    with edit_lock(root) as source, tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        folders = [p for p in source.iterdir() if p.is_dir() and not p.is_symlink()]
        if not folders:
            raise ValueError('Keine eigenen Personas zum Export vorhanden.')
        staged = Path(tmp) / 'validated.zip'
        with ZipFile(staged, 'w', compression=ZIP_DEFLATED) as output:
            for p in sorted(folders):
                validate_persona(p, engine.deny_words(resource_root))
                for filename in sorted(snapshot_verify.CAP):
                    output.write(p / filename, f'personas/{p.name}/{filename}')
        report = snapshot_verify.verify(staged, IMPORT_QUOTA)
        with archive.open('xb') as out, staged.open('rb') as src:
            import shutil
            shutil.copyfileobj(src, out)
    return report


def validate_url(location):
    url = urlsplit(location)
    if ((url.scheme != 'https' and not (url.scheme == 'http' and url.hostname in ('127.0.0.1', '::1')))
            or not url.hostname or url.username or url.password or url.fragment or url.query
            or not url.path.startswith('/') or len(location) > 512
            or any(ord(c) < 33 for c in location)):
        raise ValueError('Erlaubt: HTTPS oder HTTP an einer Loopback-IP, ohne Zugangsdaten, Query oder Fragment.')
    return url


@contextmanager
def source_db(root, *, read_only=False):
    path = root / 'sources.sqlite3'
    if read_only:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)) as db:
            yield db
        return
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=30)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS sources (name TEXT PRIMARY KEY, location TEXT, priority INTEGER, enabled INTEGER)')
        db.execute('CREATE TABLE IF NOT EXISTS cache (name TEXT PRIMARY KEY, location TEXT, revision TEXT, folder TEXT NOT NULL)')
        yield db


def registry(root, name=None, location=None, priority=50, enabled=True):
    with source_db(root) as db:
        if name is not None:
            if not ID.fullmatch(name) or not 0 <= priority <= 100:
                raise ValueError('Name (1–48 Zeichen) und Priorität (0–100) erforderlich.')
            validate_url(location)
            db.execute('INSERT OR REPLACE INTO sources VALUES (?,?,?,?)', (name, location, priority, int(enabled)))
        return [{'name': name, 'location': url, 'priority': priority, 'enabled': bool(enabled), 'cache_revision': rev}
                for name, url, priority, enabled, rev in db.execute('''SELECT s.name, s.location, s.priority, s.enabled, c.revision
                  FROM sources s LEFT JOIN cache c ON s.name=c.name AND s.location=c.location
                  ORDER BY s.priority DESC, s.name''')]


def cached_folders(root):
    if not (root / 'sources.sqlite3').exists():
        return ()
    with source_db(root, read_only=True) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cache'").fetchone():
            return ()  # Legacy registry, no cache yet.
        paths = db.execute('''SELECT c.folder FROM sources s JOIN cache c
                             ON s.name=c.name AND s.location=c.location WHERE s.enabled=1
                             ORDER BY s.priority DESC, s.name''').fetchall()
    return tuple(root / '.source-cache' / uuid.UUID(folder).hex for (folder,) in paths)


def refresh(root, name, *, resource_root=engine.ROOT):
    from source_feed import fetch
    source = next((x for x in registry(root) if x['name'] == name and x['enabled']), None)
    if source is None:
        raise ValueError('Aktive, konfigurierte Quelle erforderlich.')
    revision, personas = fetch(validate_url(source['location']), engine.deny_words(resource_root), data_root=root)
    path = root / '.source-cache'
    path.mkdir(exist_ok=True)
    if path.is_symlink():
        raise ValueError('Quellencache darf kein Symlink sein.')
    with tempfile.TemporaryDirectory(dir=path) as temp:
        staged = Path(temp)
        digest = hashlib.sha256()
        for name_, docs in sorted(personas.items()):
            folder = staged / name_for(name_)
            folder.mkdir()
            for filename, text in sorted(docs.items()):
                with (folder / filename).open('w', encoding='utf-8', newline='\n') as out:
                    out.write(text)
                digest.update(b'\0'.join([name_.encode(), filename.encode(), text.encode('utf-8')]))
            validate_persona(folder, engine.deny_words(resource_root), doc_limit=512_000)
        rev = f'{revision}:{digest.hexdigest()}'
        with source_db(root) as db:
            row = db.execute('SELECT location,enabled FROM sources WHERE name=?', (name,)).fetchone()
            if row != (source['location'], 1):
                raise ValueError('Quelle wurde während der Aktualisierung umkonfiguriert.')
            previous = db.execute('SELECT location,revision,folder FROM cache WHERE name=?', (name,)).fetchone()
            if not previous or previous[:2] != (source['location'], rev) or not (path / previous[2]).is_dir():
                folder = uuid.uuid4().hex
                staged.rename(path / folder)
                db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?,?)', (name, source['location'], rev, folder))
    return {'source': name, 'revision': rev, 'cached_personas': len(personas)}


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
    commands.add_parser('refresh').add_argument('name')
    write = commands.add_parser('edit')
    write.add_argument('id')
    write.add_argument('--bio', type=Path, required=True)
    write.add_argument('--story', type=Path, required=True)
    write.add_argument('--topic', required=True)
    write.add_argument('--replace', action='store_true')
    for command in ('import', 'export'):
        commands.add_parser(command).add_argument('archive', type=Path)
    a = parser.parse_args()
    if a.command == 'list':
        result = registry(a.data_root)
    elif a.command == 'source':
        result = registry(a.data_root, a.name, a.url, a.priority, not a.disabled)
    elif a.command == 'refresh':
        result = refresh(a.data_root, a.name)
    elif a.command == 'export':
        result = export(a.data_root, a.archive)
    elif a.command == 'import':
        result = import_archive(a.data_root, a.archive)
    else:
        result = {'persona': studio(a.data_root, a.id, a.bio.read_text(encoding='utf-8'),
                                     a.story.read_text(encoding='utf-8'), a.topic, replace=a.replace).name}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
