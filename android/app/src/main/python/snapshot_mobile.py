"""Android callbacks reuse the exact same manager and validate everything in app-private storage."""
import json
from pathlib import Path

import snapshot_manager as manager
from snapshot_catalog import OFFICIAL_MCP


def run(seed, data, command, a='', b='', c=''):
    resources, root = Path(seed), Path(data)
    if command == 'status':
        value = {'official': OFFICIAL_MCP, 'offline': manager.network_offline(root),
                 'sources': manager.sources(root), 'installed': manager.installed(root), 'downloads': manager.list_downloads(root)}
    elif command == 'official':
        value = manager.configure(root, manager.OFFICIAL, enabled=a == 'on')
    elif command == 'offline':
        value = {'offline': manager.set_network_offline(root, a == 'on')}
    elif command == 'add':
        value = manager.configure(root, a, b, community=c == 'community')
    elif command == 'test':
        value = manager.test_source(root, a)
    elif command == 'list':
        value = manager.remote_versions(root, a)
    elif command == 'preview':
        value = manager.preview(root, a, b)
    elif command == 'download':
        value = manager.download(root, a, b)
    elif command == 'verify':
        value = manager.verify_download(root, a, resource_root=resources)
    elif command == 'install':
        value = manager.install_download(root, a, resource_root=resources)
    elif command == 'activate':
        value = manager.activate(root, a, b)
    elif command == 'rollback':
        value = manager.rollback(root)
    elif command == 'import':
        value = manager.import_local(root, Path(a), b, c, resource_root=resources)
    elif command == 'backup':
        value = manager.backup(root, Path(a))
    else:
        raise ValueError('Unbekannter Snapshot-Vorgang.')
    return json.dumps(value, ensure_ascii=False, indent=2)
