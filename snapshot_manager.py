"""Local persona libraries, explicit MCP snapshots and atomic selection.

Official data and user edits have different stores. Network calls are opt-in;
this module never contacts a source while opening the catalog or indexing.
"""
from contextlib import closing, contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
import uuid
from zipfile import ZIP_DEFLATED, ZipFile

import ed25519_verify
import engine
import persona_sources
from runtime_control import require_network_allowed, network_offline, set_network_offline
from source_feed import CatalogConnection, paginate
import snapshot_catalog as contract
import snapshot_updates as updates
import snapshot_verify

OFFICIAL = 'official-error-wtf'
STORE = '.persona-libraries'
MAX_LIBS = 40
IMPORT_BYTES = 192_000_000


def sources(root):
    saved = persona_sources.registry(Path(root))
    official = next((r for r in saved if r['name'] == OFFICIAL), None)
    own = [{'kind': 'community' if r['name'].startswith('community-') else 'own', **r}
           for r in saved if r['name'] != OFFICIAL and r['location'] != contract.OFFICIAL_MCP]
    return [{'name': OFFICIAL, 'location': contract.OFFICIAL_MCP, 'kind': 'official', 'priority': 50,
             'enabled': bool(official and official['enabled'] and official['location'] == contract.OFFICIAL_MCP)}] + own


def configure(root, name, url=None, *, enabled=True, community=False):
    if name == OFFICIAL:
        if url not in (None, contract.OFFICIAL_MCP) or community:
            raise ValueError('Die offizielle Quelle hat einen festen Endpunkt.')
        url = contract.OFFICIAL_MCP
    elif not url or url == contract.OFFICIAL_MCP:
        raise ValueError('Eigene Quelle benötigt einen anderen MCP-Endpunkt.')
    if community and not name.startswith('community-'):
        name = 'community-' + name
    persona_sources.registry(Path(root), name, url, 50, enabled)
    return next(row for row in sources(root) if row['name'] == name)


def connect(root, source):
    require_network_allowed(root)
    target = next((r for r in sources(root) if r['name'] == source and r['enabled']), None)
    if target is None:
        raise ValueError('Quelle ist nicht aktiviert; keine Verbindung wurde aufgebaut.')
    mcp = CatalogConnection(persona_sources.validate_url(target['location']), data_root=Path(root))
    hello = mcp.initialize()
    return mcp, hello


def test_source(root, source):
    mcp, hello = connect(root, source)
    value = mcp.send('tools/list', {})
    tools = value.get('tools')
    if not isinstance(tools, list) or not {'get_manifest', 'list_personas'} <= {t['name'] for t in tools if isinstance(t, dict) and 'name' in t}:
        raise ValueError('MCP bietet keinen kompatiblen Persona-Katalog.')
    manifest = mcp.tool('get_manifest')
    return {'protocol': hello['protocolVersion'], 'tools': sorted(t['name'] for t in tools), 'manifest': manifest}


def remote_versions(root, source):
    mcp, _ = connect(root, source)
    rows = list(paginate(lambda cur: mcp.tool('list_snapshots', offset=cur), 'next_offset', contract.MAX_SNAPSHOTS))
    latest = mcp.tool('get_latest_snapshot')
    if not rows:
        if latest != {'available': False, 'snapshot': None}:
            raise ValueError('Inkonsistente Snapshot-Liste.')
        return {'latest': None, 'items': []}
    version = contract.descriptor(latest.get('snapshot'))['version']
    versions = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Ungültiger Eintrag in der Snapshot-Liste.')
        updates.version_key(row.get('version'))
        versions.append(row['version'])
    if len(versions) != len(set(versions)) or version not in versions:
        raise ValueError('Inkonsistente Snapshot-Liste.')
    return {'latest': version, 'items': rows}


def preview(root, source, ver=''):
    mcp, _ = connect(root, source)
    selected = contract.descriptor(mcp.tool('get_snapshot_manifest', version=ver).get('snapshot'))
    if ver and selected['version'] != ver:
        raise ValueError('Quelle antwortet mit einer anderen Snapshot-Version.')
    page = mcp.tool('list_personas', version=selected['version'], limit=8)
    ids = page.get('items')
    if not isinstance(ids, list) or not 1 <= len(ids) <= 8:
        raise ValueError('Ungültige Persona-Vorschau.')
    return {'snapshot': selected, 'persona_preview': [contract.persona_id(x) for x in ids]}


def safe_dir(path, *, create=False):
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise ValueError('Unsicheres lokales Bibliotheksverzeichnis.')
    return path


def checked_object(root, identifier):
    if not isinstance(identifier, str) or uuid.UUID(identifier).hex != identifier:
        raise ValueError('Ungültige lokale Bibliothekskennung.')
    return safe_dir(safe_dir(root) / identifier)


def store(root, *, create=False):
    path = Path(root) / STORE
    if not create and not path.exists() and not path.is_symlink():
        return None
    return safe_dir(path, create=create)


def dbfile(base):
    path = base / 'selection.sqlite3'
    if path.is_symlink() or path.exists() and not path.is_file():
        raise ValueError('Ungeeignete Bibliotheksdatenbank.')
    return path


@contextmanager
def state(root, *, write=False):
    base = store(root, create=write)
    path = dbfile(base) if base is not None else None
    if not write and (path is None or not path.exists()):
        yield None, base
        return
    connection = str(path) if write else path.absolute().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(connection, uri=not write, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        if write:
            db.execute('CREATE TABLE IF NOT EXISTS objects (id TEXT PRIMARY KEY, slot TEXT, version TEXT, trust TEXT, digest TEXT, UNIQUE(slot,version))')
            db.execute('CREATE TABLE IF NOT EXISTS layout (id INTEGER PRIMARY KEY CHECK(id=1), current TEXT NOT NULL, previous TEXT NOT NULL)')
            db.execute("INSERT OR IGNORE INTO layout VALUES (1,'[]','[]')")
        yield db, base


def selections(db):
    row = db.execute('SELECT current,previous FROM layout WHERE id=1').fetchone()
    return json.loads(row['current']), json.loads(row['previous'])


def installed(root):
    with state(root) as (db, _):
        if db is None:
            return []
        current, _ = selections(db)
        return [dict(row) | {'active': row['id'] in current} for row in db.execute(
            'SELECT * FROM objects ORDER BY slot, version')]


def active_layers(root):
    with state(root) as (db, base):
        if db is None:
            return ()
        current, _ = selections(db)
        return tuple(safe_dir(checked_object(base / 'objects', name) / 'personas') for name in current)


def fetch_part(url, entry, output, root):
    # Use the selected source's original scheme/host/port; never follow redirects,
    # credentials, proxy environment variables, or URL strings from a remote manifest.
    kind = http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection
    require_network_allowed(root)
    deadline = time.monotonic() + 180
    with closing(kind(url.hostname, url.port, timeout=12)) as conn:
        conn.request('GET', entry['path'], headers={'Accept-Encoding': 'identity'})
        with conn.getresponse() as response:
            if response.status != 200 or response.getheader('Content-Encoding', 'identity').lower() != 'identity':
                raise ValueError('Download verweigert oder unerwartete Weiterleitung.')
            length = response.getheader('Content-Length')
            if length is not None and (not length.isdecimal() or length != str(entry['bytes'])):
                raise ValueError('Angekündigte Downloadgröße stimmt nicht.')
            seen = 0
            digest = hashlib.sha256()
            with output.open('xb') as out:
                while block := response.read1(65536):
                    seen += len(block)
                    if seen > entry['bytes'] or time.monotonic() > deadline:
                        raise ValueError('Download überschreitet Zeit- oder Größenlimit.')
                    out.write(block)
                    digest.update(block)
            if seen != entry['bytes'] or digest.hexdigest() != entry['sha256']:
                raise ValueError('Download stimmt nicht mit SHA-256 oder Größe überein.')


def download(root, source, ver=''):
    mcp, _ = connect(root, source)
    info = contract.descriptor(mcp.tool('get_snapshot_manifest', version=ver).get('snapshot'))
    if ver and ver != info['version']:
        raise ValueError('Downloadversion stimmt nicht überein.')
    if (source == OFFICIAL) and not info['signed']:
        raise ValueError('Offizielle Snapshots müssen signiert sein.')
    inbox = safe_dir(store(root, create=True) / 'downloads', create=True)
    with tempfile.TemporaryDirectory(prefix='.download-', dir=inbox) as name:
        folder = Path(name)
        for part, entry in info['files'].items():
            fetch_part(mcp.url, entry, folder / contract.VERSION_FILES[part], root)
        (folder / 'download.json').write_text(json.dumps({'snapshot': info, 'source': source}), encoding='utf-8')
        require_network_allowed(root)
        updates.sync_tree(folder)
        identifier = uuid.uuid4().hex
        folder.rename(inbox / identifier)
        updates.sync_directory(inbox)
    return {'download': identifier, 'snapshot': info}


def list_downloads(root):
    base = store(root)
    if base is None or not (base / 'downloads').exists():
        return []
    rows = []
    for folder in sorted(safe_dir(base / 'downloads').iterdir()):
        if folder.name.startswith('.'):
            continue
        candidate = checked_object(base / 'downloads', folder.name)
        record = contract.unique_json(contract.read(candidate / 'download.json', 16000))
        descriptor = contract.descriptor(record['snapshot'])
        rows.append({'id': folder.name, 'source': record['source'], 'version': descriptor['version']})
    return rows


def downloaded(root, identifier, resource_root):
    inbox = store(root)
    if inbox is None:
        raise ValueError('Keine Downloads vorhanden.')
    folder = checked_object(inbox / 'downloads', identifier)
    record = contract.unique_json(contract.read(folder / 'download.json', 16000))
    source = record['source']
    info = contract.descriptor(record['snapshot'])
    for part, expected in info['files'].items():
        if contract.digest_file(folder / contract.VERSION_FILES[part], expected['bytes']) != (expected['sha256'], expected['bytes']):
            raise ValueError('Download wurde nach dem Speichern verändert.')
    manifest_file = folder / 'manifest.json'
    data = contract.read(manifest_file)
    manifest = contract.snapshot_manifest(data)
    if (manifest['version'] != info['version'] or manifest['bytes'] != info['payload_bytes']
            or len(contract.complete_inventory(manifest['files'])) != info['persona_count']):
        raise ValueError('Quellenangabe und Manifest stimmen nicht überein.')
    trust = 'unsigned'
    if info['signed']:
        pin = resource_root / 'PERSONA_PUBLISHER.pem' if source == OFFICIAL else folder / 'publisher.pem'
        try:
            signature = contract.read(folder / 'manifest.sig', 64)
            received = contract.read(folder / 'publisher.pem', 4096)
            publisher = ed25519_verify.verify(data, signature, contract.read(pin, 4096))
            if manifest.get('publisher') != publisher or ed25519_verify.fingerprint(received) != publisher:
                raise ValueError('Gelieferter Schlüssel stimmt nicht mit der Signatur überein.')
        except ImportError as exc:
            raise ValueError('Für signierte Snapshots fehlt die lokale Ed25519-Komponente (cryptography).') from exc
        trust = 'pinned-official' if source == OFFICIAL else 'signed-unpinned'
    elif source == OFFICIAL or manifest['schema'] != 1:
        raise ValueError('Signatur des Snapshots fehlt.')
    return folder, source, data, manifest, trust


def verify_download(root, identifier, *, resource_root=engine.ROOT):
    folder, source, _, manifest, trust = downloaded(root, identifier, resource_root)
    payload = snapshot_verify.verify(folder / 'persona-snapshot.zip', manifest['bytes'])
    if payload['files'] != manifest['files']:
        raise ValueError('Paketinhalt stimmt nicht mit den Prüfsummen überein.')
    return {'download': identifier, 'version': manifest['version'], 'integrity': 'verified', 'trust': trust, 'source': source}


def _install(root, slot, version, trust, loader, *, resource_root, expected=None, data=None):
    if not persona_sources.ID.fullmatch(slot):
        raise ValueError('Ungültiger Bibliotheksname.')
    updates.version_key(version)
    objects = safe_dir(store(root, create=True) / 'objects', create=True)
    with tempfile.TemporaryDirectory(prefix='.install-', dir=objects) as name:
        folder = Path(name)
        inventory = loader(folder)
        names = contract.complete_inventory(inventory)
        if expected is not None and inventory != expected:
            raise ValueError('Paketinhalt stimmt nicht mit dem Manifest überein.')
        words = engine.deny_words(resource_root)
        for person in names:
            persona_sources.validate_persona(folder / 'personas' / person, words, doc_limit=512_000)
        if data is None:
            data = json.dumps({'schema': 1, 'version': version, 'files': inventory,
                               'bytes': updates.file_bytes(inventory)}, sort_keys=True, separators=(',', ':')).encode()
        updates.check_files(folder, inventory)
        (folder / 'manifest.json').write_bytes(data)
        digest = updates.sha(data)
        updates.sync_tree(folder)
        with state(root, write=True) as (db, _):
            existing = db.execute('SELECT * FROM objects WHERE slot=? AND version=?', (slot, version)).fetchone()
            if existing:
                if existing['digest'] != digest or existing['trust'] != trust:
                    raise ValueError('Bibliotheksversion hat bereits andere Inhalte; neue Versionsnummer verwenden.')
                checked_installed(db, objects, existing['id'])
                return dict(existing)
            if db.execute('SELECT COUNT(*) FROM objects').fetchone()[0] >= MAX_LIBS:
                raise ValueError('Lokale Bibliotheksanzahl hat das Sicherheitslimit erreicht.')
            identifier = uuid.uuid4().hex
            folder.rename(objects / identifier)
            updates.sync_directory(objects)
            db.execute('INSERT INTO objects VALUES (?,?,?,?,?)', (identifier, slot, version, trust, digest))
            return {'id': identifier, 'slot': slot, 'version': version, 'trust': trust, 'digest': digest}


def install_download(root, identifier, *, resource_root=engine.ROOT):
    folder, source, data, manifest, trust = downloaded(root, identifier, resource_root)
    return _install(root, source, manifest['version'], trust,
                    lambda output: snapshot_verify.verify(folder / 'persona-snapshot.zip', manifest['bytes'], output)['files'],
                    resource_root=resource_root, expected=manifest['files'], data=data)


def import_local(root, path, slot, version='1.0.0', *, manifest_path=None, resource_root=engine.ROOT):
    """Import ZIP or a local directory (with or without an unsigned JSON manifest)."""
    if slot == OFFICIAL:
        raise ValueError('Name der offiziellen Bibliothek ist reserviert.')
    path = Path(path)
    if path.is_symlink():
        raise ValueError('Keine symbolischen Links für Bibliotheksimporte.')
    if path.is_dir() and manifest_path is None and (path / 'manifest.json').exists():
        manifest_path = path / 'manifest.json'
    if manifest_path is not None:
        manifest = contract.snapshot_manifest(contract.read(Path(manifest_path)))
        if manifest['schema'] != 1:
            raise ValueError('Signierte Metadaten benötigen den verifizierten Downloadpfad.')
        version = manifest['version']
    else:
        manifest = None
    def load(output):
        if not path.is_dir():
            contract.regular(path, contract.MAX_ARCHIVE)
            return snapshot_verify.verify(path, IMPORT_BYTES, output)['files']
        corpus = safe_dir(path / 'personas') if (path / 'personas').exists() else path
        output_corpus = output / 'personas'
        output_corpus.mkdir()
        words = engine.deny_words(resource_root)
        inventory = {}
        size = 0
        for folder in sorted(corpus.iterdir()):
            if corpus == path and manifest_path is not None and folder == Path(manifest_path):
                continue
            name = contract.persona_id(folder.name)
            persona_sources.validate_persona(folder, words, doc_limit=512_000)
            target = output_corpus / name
            target.mkdir()
            for document in contract.DOCUMENTS:
                value = contract.read(folder / document, 512_000)
                size += len(value)
                if size > IMPORT_BYTES:
                    raise ValueError('Lokale Bibliothek überschreitet die Importgrenze.')
                (target / document).write_bytes(value)
                inventory[f'personas/{name}/{document}'] = {'sha256': updates.sha(value), 'bytes': len(value)}
        return inventory
    return _install(root, slot, version, 'unsigned', load, resource_root=resource_root,
                    expected=None if manifest is None else manifest['files'])


def checked_installed(db, objects, identifier):
    row = db.execute('SELECT * FROM objects WHERE id=?', (identifier,)).fetchone()
    if row is None:
        raise ValueError('Bibliothek wurde nicht installiert.')
    folder = checked_object(objects, identifier)
    data = contract.read(folder / 'manifest.json')
    if updates.sha(data) != row['digest']:
        raise ValueError('Lokales Manifest wurde verändert.')
    updates.check_files(folder, contract.snapshot_manifest(data)['files'])
    return row


def activate(root, identifier, mode='replace'):
    """Replace the selected source only, or layer it before the other libraries."""
    if mode not in ('replace', 'merge'):
        raise ValueError('Unbekannter Aktivierungsmodus.')
    with state(root, write=True) as (db, base):
        objects = base / 'objects'
        row = checked_installed(db, objects, identifier)
        current, _ = selections(db)
        rest = [item for item in current if item != identifier and (mode == 'merge' or
                db.execute('SELECT slot FROM objects WHERE id=?', (item,)).fetchone()['slot'] != row['slot'])]
        following = [identifier, *rest]
        if following != current:
            db.execute('UPDATE layout SET current=?,previous=? WHERE id=1', (json.dumps(following), json.dumps(current)))
    return {'active': following, 'changed': following != current}


def rollback(root):
    with state(root, write=True) as (db, base):
        current, previous = selections(db)
        if current == previous:
            raise ValueError('Keine frühere Bibliotheksauswahl.')
        for identifier in previous:
            checked_installed(db, base / 'objects', identifier)
        db.execute('UPDATE layout SET current=?,previous=? WHERE id=1', (json.dumps(previous), json.dumps(current)))
    return {'active': previous, 'changed': True}


def backup(root, output):
    """Write portable copies of active libraries; never export source URLs or settings."""
    output = Path(output)
    with state(root) as (db, base):
        if db is None:
            raise ValueError('Keine installierte Bibliothek.')
        current, _ = selections(db)
        if not current:
            raise ValueError('Keine aktive Bibliothek zum Sichern.')
        with tempfile.TemporaryDirectory(prefix='.backup-', dir=output.parent) as temp:
            archive = Path(temp) / 'libraries.zip'
            with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as out:
                rows = []
                for identifier in current:
                    row = checked_installed(db, base / 'objects', identifier)
                    folder = checked_object(base / 'objects', identifier)
                    rows.append({'folder': identifier, 'version': row['version']})
                    for p in (folder / 'personas').rglob('*.md'):
                        out.write(p, identifier + '/' + p.relative_to(folder).as_posix())
                out.writestr('layout.json', json.dumps({'schema': 1, 'libraries': rows}))
            with archive.open('rb') as src, output.open('xb') as dst:
                shutil.copyfileobj(src, dst)
    return {'libraries': len(rows), 'bytes': output.stat().st_size}
