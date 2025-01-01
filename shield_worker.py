"""Independent weekly download/validation worker. It never writes system settings."""
import argparse
import hmac
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from shield import (
    SOURCES,
    compile_snapshot,
    load_snapshot,
    read_bounded,
    selected_sources,
    snapshot_diff,
    write_candidate,
)
from shield_hosts import PROFILES, digest, json_bytes

PLATFORMS = ('linux', 'windows', 'macos', 'android')
PERIOD = timedelta(days=7)


def policy_plan(profile, platform, *, aggressive=False):
    if platform not in PLATFORMS or profile == 'custom':
        raise ValueError('worker needs a built-in profile and target platform')
    if profile == 'aggressive' and not aggressive:
        raise ValueError('aggressive worker needs separate acknowledgement')
    sources = selected_sources(profile, platform)
    policy = {'schema': 1, 'profile': profile, 'platform': platform, 'source_ids': sources,
              'source_specs': [SOURCES[key].__dict__ for key in sources],
              'period_days': 7, 'apply_system': False}
    return {**policy, 'approval': digest(json_bytes(policy))}


def enroll(folder, profile, platform, approval, *, aggressive=False):
    policy = policy_plan(profile, platform, aggressive=aggressive)
    if not hmac.compare_digest(policy['approval'], approval):
        raise ValueError('approval does not match the exact worker source scope')
    folder.mkdir(mode=0o700, exist_ok=True)
    with (folder / 'consent.json').open('xb') as stream:
        stream.write(json_bytes(policy))
    return {'status': 'enrolled', 'active_system_rules_changed': False}


def stop(folder):
    folder.mkdir(mode=0o700, exist_ok=True)
    try:
        with (folder / 'STOP').open('x', encoding='ascii') as stream:
            stream.write('Withdrawn. Start a new store with fresh scope approval to re-enroll.\n')
    except FileExistsError:
        pass
    return {'status': 'disabled', 'active_system_rules_changed': False}


def _policy(folder):
    file = folder / 'consent.json'
    if (folder / 'STOP').exists() or not file.is_file():
        return None
    stored = json.loads(read_bounded(file, 65_536))
    if not isinstance(stored, dict) or stored.get('platform') not in PLATFORMS or stored.get('profile') not in PROFILES:
        raise ValueError('invalid worker consent')
    expected = policy_plan(stored['profile'], stored['platform'], aggressive=stored['profile'] == 'aggressive')
    if stored != expected:
        raise ValueError('source policy changed; renewed consent required')
    return expected


def tick(folder):
    policy = _policy(folder)
    if policy is None:
        return {'status': 'disabled', 'active_system_rules_changed': False}
    with closing(sqlite3.connect(folder / 'worker.sqlite3', timeout=1)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS candidate (
            policy TEXT PRIMARY KEY, version TEXT NOT NULL, checked_at TEXT NOT NULL
        )''')
        if _policy(folder) != policy:
            return {'status': 'disabled', 'active_system_rules_changed': False}
        now = datetime.now(timezone.utc)
        last = db.execute('SELECT version, checked_at FROM candidate WHERE policy=?', (policy['approval'],)).fetchone()
        if last and now < datetime.fromisoformat(last[1]) + PERIOD:
            return {'status': 'not-due', 'latest_version': last[0],
                    'next_check': (datetime.fromisoformat(last[1]) + PERIOD).isoformat(),
                    'active_system_rules_changed': False}
        old = load_snapshot(folder / (last[0] + '.json')) if last else None
        row = compile_snapshot(policy['profile'], policy['platform'], allow_network=True,
                               aggressive=policy['profile'] == 'aggressive')
        if _policy(folder) != policy:
            return {'status': 'disabled', 'active_system_rules_changed': False}
        delta = snapshot_diff(row, old)
        version = row['version']
        file = folder / (version + '.json')
        if file.exists():
            if load_snapshot(file)['version'] != version:
                raise ValueError('existing candidate checksum mismatch')
        else:
            write_candidate(file, row)
        changes = {name: len(values) for name, values in delta.items()}
        large = bool(old and sum(changes.values()) > max(100, len(old['domains']) // 10))
        checked = datetime.now(timezone.utc)
        db.execute('INSERT OR REPLACE INTO candidate VALUES (?, ?, ?)', (policy['approval'], version, checked.isoformat()))
    return {'status': 'candidate-review', 'version': version, 'snapshot': str(file), 'delta': changes,
            'large_change': large, 'last_check': checked.isoformat(), 'next_check': (checked + PERIOD).isoformat(),
            'active_system_rules_changed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--storage', type=Path, required=True)
    actions = parser.add_subparsers(dest='operation', required=True)
    for name in ('plan', 'enroll'):
        action = actions.add_parser(name)
        action.add_argument('--profile', choices=('standard', 'strong', 'aggressive'), required=True)
        action.add_argument('--platform', choices=PLATFORMS, required=True)
        action.add_argument('--accept-aggressive', action='store_true')
        if name == 'enroll':
            action.add_argument('--approve', required=True)
    actions.add_parser('stop')
    actions.add_parser('tick')
    args = parser.parse_args()
    try:
        if args.operation == 'plan':
            result = policy_plan(args.profile, args.platform, aggressive=args.accept_aggressive)
        elif args.operation == 'enroll':
            result = enroll(args.storage, args.profile, args.platform, args.approve, aggressive=args.accept_aggressive)
        elif args.operation == 'tick':
            result = tick(args.storage)
        else:
            result = stop(args.storage)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, sqlite3.Error, RecursionError) as exc:
        parser.exit(2, f'Shield Worker: {exc}\n')


if __name__ == '__main__':
    main()
