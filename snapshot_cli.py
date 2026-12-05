"""Portable CLI for the same real snapshot operations as the GUI."""
import argparse
import json
from pathlib import Path

import engine
import snapshot_manager as manager


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-root', type=Path, default=engine.DATA_ROOT)
    actions = p.add_subparsers(dest='operation', required=True)
    for key in ('status', 'rollback', 'downloads'):
        actions.add_parser(key)
    official = actions.add_parser('official')
    official.add_argument('state', choices=('enable', 'disable'))
    off = actions.add_parser('offline')
    off.add_argument('state', choices=('on', 'off'))
    add = actions.add_parser('source')
    add.add_argument('name')
    add.add_argument('url')
    add.add_argument('--community', action='store_true')
    add.add_argument('--disabled', action='store_true')
    for key in ('test', 'list', 'preview', 'download'):
        sub = actions.add_parser(key)
        sub.add_argument('source')
        if key in ('preview', 'download'):
            sub.add_argument('version', nargs='?', default='')
    for key in ('verify', 'install', 'activate'):
        sub = actions.add_parser(key)
        sub.add_argument('id')
        if key == 'activate':
            sub.add_argument('--mode', choices=('replace', 'merge'), default='replace')
    local = actions.add_parser('import')
    local.add_argument('path', type=Path)
    local.add_argument('library')
    local.add_argument('version', nargs='?', default='1.0.0')
    local.add_argument('--manifest', type=Path)
    actions.add_parser('backup').add_argument('path', type=Path)
    args = p.parse_args(argv)
    root = args.data_root
    operation = args.operation
    try:
        if operation == 'official':
            result = manager.configure(root, manager.OFFICIAL, enabled=args.state == 'enable')
        elif operation == 'offline':
            result = {'offline': manager.set_network_offline(root, args.state == 'on')}
        elif operation == 'source':
            result = manager.configure(root, args.name, args.url, enabled=not args.disabled, community=args.community)
        elif operation in ('test', 'list', 'preview', 'download'):
            fun = {'test': manager.test_source, 'list': manager.remote_versions, 'preview': manager.preview,
                   'download': manager.download}[operation]
            result = fun(root, args.source, *([args.version] if operation in ('preview', 'download') else []))
        elif operation == 'verify':
            result = manager.verify_download(root, args.id)
        elif operation == 'install':
            result = manager.install_download(root, args.id)
        elif operation == 'activate':
            result = manager.activate(root, args.id, args.mode)
        elif operation == 'import':
            result = manager.import_local(root, args.path, args.library, args.version, manifest_path=args.manifest)
        elif operation == 'rollback':
            result = manager.rollback(root)
        elif operation == 'backup':
            result = manager.backup(root, args.path)
        elif operation == 'downloads':
            result = manager.list_downloads(root)
        else:
            result = {'sources': manager.sources(root), 'installed': manager.installed(root), 'offline': manager.network_offline(root)}
    except (OSError, ValueError, TimeoutError) as error:
        p.exit(2, f'Snapshot operation refused: {error}\n')
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
