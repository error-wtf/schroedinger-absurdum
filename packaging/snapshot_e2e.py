"""Exercise the complete app profile against the official and a distinct local MCP."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import threading
from zipfile import ZipFile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
import engine
import persona_sources
import snapshot_catalog
import snapshot_manager as api
from persona_mcp import http_app, make_server


p = argparse.ArgumentParser(description=__doc__)
p.add_argument('work', type=Path)
p.add_argument('--catalog-dir', type=Path, required=True)
a = p.parse_args()
work = a.work.resolve()
work.mkdir(mode=0o700)
root = work / 'client'
os.environ['SCHROEDINGER_DATA_DIR'] = str(root)
assert not api.sources(root)[0]['enabled']
try:
    api.test_source(root, api.OFFICIAL)
except ValueError as exc:
    assert 'nicht aktiviert' in str(exc)
else:
    raise AssertionError('Official source contacted while disabled.')
print('Official source OFF by default', flush=True)
assert api.configure(root, api.OFFICIAL)['enabled']
assert api.test_source(root, api.OFFICIAL)['manifest']['persona_count'] == 48
assert api.remote_versions(root, api.OFFICIAL)['latest'] == '1.1.0'
assert api.preview(root, api.OFFICIAL, '1.0.0')['persona_preview']
my = persona_sources.studio(root, 'LOCAL_E2E', 'Fiktive Biografie.', 'Fiktive Geschichte.', 'Papierboot mit Segel falten')
prior_hash = hashlib.sha256((my / 'queries.md').read_bytes()).hexdigest()
ids = {}
for version in ('1.0.0', '1.1.0'):
    got = api.download(root, api.OFFICIAL, version)
    identifier = got['download']
    assert api.verify_download(root, identifier)['trust'] == 'pinned-official'
    row = api.install_download(root, identifier)
    ids[version] = row['id']
    assert api.activate(root, row['id'])['active'] == [row['id']]
    assert 'LOCAL_E2E' in engine.catalog_ids(engine.ROOT, root)
    print('Official downloaded+verified+installed+activated', version, flush=True)
assert api.rollback(root)['active'] == [ids['1.0.0']]
assert hashlib.sha256((my / 'queries.md').read_bytes()).hexdigest() == prior_hash
archive = work / 'local-export.zip'
assert persona_sources.export(root, archive)['files']
assert persona_sources.import_archive(work / 'reimported', archive) == ['LOCAL_E2E']
unsigned = api.import_local(root, archive, 'local-edit-copy', '1.0.0')
assert api.activate(root, unsigned['id'], 'merge')['active'] == [unsigned['id'], ids['1.0.0']]
assert api.import_local(root, engine.ROOT / 'templates', 'templates')['trust'] == 'unsigned'
assert api.backup(root, work / 'backup.zip')['libraries'] == 2
with ZipFile(work / 'backup.zip') as archive:
    assert archive.testzip() is None
print('Custom export/reimport; local directory import; merge and rollback verified', flush=True)

with socket.socket(socket.AF_INET) as listener:
    listener.bind(('127.0.0.1', 0))
    listener.listen(32)
    port = listener.getsockname()[1]
    catalog = snapshot_catalog.ReleaseCatalog(a.catalog_dir, engine.ROOT / 'PERSONA_PUBLISHER.pem')
    app = make_server(None, port=port, catalog=catalog)
    server = uvicorn.Server(uvicorn.Config(http_app(app, catalog), log_level='critical', access_log=False, proxy_headers=False))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    thread.start()
    try:
        peer = api.configure(root, 'roundtrip', f'http://127.0.0.1:{port}/mcp', community=True)['name']
        assert api.test_source(root, peer)['manifest']['version'] == '1.1.0'
        got = api.download(root, peer, '1.0.0')
        assert api.verify_download(root, got['download'])['trust'] == 'signed-unpinned'
        candidate = api.install_download(root, got['download'])
        assert candidate['slot'] == 'community-roundtrip'
        print('Own local MCP on distinct address, download and install without official key pin', flush=True)
        assert api.set_network_offline(root, True)
        try:
            api.test_source(root, peer)
        except ValueError as exc:
            assert 'Offline-Modus' in str(exc)
        else:
            raise AssertionError('Offline did not refuse a working peer.')
    finally:
        server.should_exit = True
        thread.join(timeout=12)
        assert not thread.is_alive()
assert api.configure(root, api.OFFICIAL, enabled=False)['enabled'] is False
assert engine.sample_local(engine.ROOT, root, 6)
assert 'LOCAL_E2E' in engine.catalog_ids(engine.ROOT, root)
print('OFFLINE after download preserved the signed versions and custom persona', flush=True)
print('APP_SNAPSHOT_E2E_PASS', flush=True)
