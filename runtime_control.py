"""Persistent, local-only persona scheduler; independent of any model or DNS."""

import argparse
from contextlib import closing, contextmanager
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import sys
import time

READY_ACTIONS = ('start', 'pause', 'resume', 'stop', 'kill', 'reset-kill')
RUNTIME_FILE = 'runtime.sqlite3'
NETWORK_FILE = 'network-choice'


def network_offline(root):
    marker = Path(root) / NETWORK_FILE
    try:
        info = marker.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_size not in (7, 8):
        raise ValueError('Netzwerkfreigabe: ungültige Offline-Einstellung.')
    with marker.open('rb') as file:
        value = file.read(9)
    if value not in (b'offline\n', b'online\n'):
        raise ValueError('Netzwerkfreigabe: ungültige Offline-Einstellung.')
    return value == b'offline\n'


def set_network_offline(root, offline):
    from tempfile import NamedTemporaryFile
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(prefix='.network-', dir=root, delete=False) as file:
        file.write(b'offline\n' if offline else b'online\n')
        file.flush()
        os.fsync(file.fileno())
    staged = Path(file.name)
    try:
        staged.replace(root / NETWORK_FILE)
    finally:
        staged.unlink(missing_ok=True)
    return network_offline(root)


def require_network_allowed(data_root=None):
    """Check the existing client profile without creating state or granting consent."""
    override = os.environ.get('SCHROEDINGER_DATA_DIR')
    if override:
        profiles = [Path(override)]
    else:
        if sys.platform == 'win32':
            base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'SchroedingerData'
        elif sys.platform == 'darwin':
            base = Path.home() / 'Library' / 'Application Support' / 'Schroedinger'
        else:
            base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'schroedinger'
        profiles = [base, Path(__file__).resolve().parent]  # installed launcher and legacy direct CLI
    if data_root is not None:
        profiles.append(Path(data_root))
    for profile in dict.fromkeys(profiles):
        try:
            if network_offline(profile):
                raise ValueError('Offline-Modus aktiv: keine neuen Netzwerkanfragen.')
        except OSError as exc:
            raise ValueError('Netzwerkfreigabe: Offline-Einstellung nicht lesbar.') from exc
        path = profile / RUNTIME_FILE
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ValueError('Netzwerkfreigabe: lokaler Status kann nicht gelesen werden.') from exc
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Netzwerkfreigabe: ungeeignete lokale Zustandsdatei.')
        try:
            with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
                row = db.execute('SELECT state FROM runtime WHERE id=1').fetchone()
        except sqlite3.Error as exc:
            raise ValueError('Netzwerkfreigabe: lokaler Status ist nicht lesbar.') from exc
        if row == ('killed',):
            raise ValueError('Notstopp aktiv: keine neuen Netzwerkanfragen.')
        if row not in {('stopped',), ('running',), ('paused',)}:
            raise ValueError('Netzwerkfreigabe: ungültiger lokaler Status.')


class LocalRuntime:
    def __init__(self, resources, data, *, interval=(60, 120), clock=time.time):
        low, high = interval
        if not 60 <= low <= high <= 120:
            raise ValueError('Der lokale Zyklus muss zwischen 60 und 120 Sekunden liegen.')
        self.resources = Path(resources)
        self.data = Path(data)
        self.interval = (low, high)
        self.clock = clock

    @contextmanager
    def transaction(self):
        self.data.mkdir(parents=True, mode=0o700, exist_ok=True)
        path = self.data / RUNTIME_FILE
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        except FileExistsError:
            if path.is_symlink() or not path.is_file():
                raise ValueError('Ungeeignete Runtime-Zustandsdatei.')
        else:
            os.close(fd)
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS runtime (
                id INTEGER PRIMARY KEY CHECK(id=1),
                state TEXT NOT NULL CHECK(state IN ('stopped','running','paused','killed')),
                next_at REAL, cycles INTEGER NOT NULL, previous TEXT,
                story TEXT NOT NULL, candidates TEXT NOT NULL
            )''')
            db.execute("INSERT OR IGNORE INTO runtime VALUES (1,'stopped',NULL,0,NULL,'{}','[]')")
            yield db, db.execute('SELECT * FROM runtime WHERE id=1').fetchone()

    @staticmethod
    def report(row):
        return {'state': row['state'], 'next_at': row['next_at'], 'cycles': row['cycles'],
                'active_persona': row['previous'], 'candidates': json.loads(row['candidates']),
                'network_mode': 'none'}

    def status(self):
        with self.transaction() as (_, row):
            return self.report(row)

    def now(self):
        now = self.clock()
        if not math.isfinite(now) or now < 0:
            raise ValueError('Ungültige lokale Uhrzeit.')
        return now

    def deadline(self, now):
        from engine import R

        return now + R.uniform(*self.interval)

    def action(self, command):
        with self.transaction() as (db, row):
            state = row['state']
            if command == 'kill':
                target = 'killed'
            elif command == 'stop':
                target = state if state == 'killed' else 'stopped'
            elif (state, command) in {('stopped', 'start'), ('paused', 'resume')}:
                target = 'running'
            elif state == 'running' and command == 'pause':
                target = 'paused'
            elif state == 'killed' and command == 'reset-kill':
                target = 'stopped'
            else:
                raise ValueError(f'Aktion {command!r} ist im Zustand {state!r} nicht zulässig.')
            deadline = self.deadline(self.now()) if target == 'running' else None
            db.execute('UPDATE runtime SET state=?, next_at=? WHERE id=1', (target, deadline))
            return self.report(db.execute('SELECT * FROM runtime WHERE id=1').fetchone())

    def tick(self):
        from engine import R, StoryRotation, deny_words, generate, open_catalog
        from snapshot_updates import active_snapshot

        with self.transaction() as (db, row):
            if row['state'] != 'running':
                return []
            now = self.now()
            if row['next_at'] is None or now < row['next_at']:
                return []
            story = StoryRotation(self.resources / 'persona_axes.json', R)
            saved = json.loads(row['story'])
            if saved:
                story.frame = saved['frame']
                story.remaining = saved['remaining']
                story.scene = saved['scene']
            snapshot = active_snapshot(self.data / '.snapshots')
            words = deny_words(self.resources)
            batch, previous = [], row['previous']
            with open_catalog(self.resources, self.data, snapshot=snapshot) as catalog:
                for _ in range(2):
                    candidate = generate(catalog, words, previous)
                    candidate['type'], candidate['story'] = story.advance()
                    previous = candidate['persona']
                    batch.append(candidate)
            state = dict(frame=story.frame, remaining=story.remaining, scene=story.scene)
            # Commit the whole pair together. No catch-up bursts after a long stop.
            db.execute('UPDATE runtime SET next_at=?, cycles=cycles+1, previous=?, story=?, candidates=? WHERE id=1',
                       (self.deadline(self.now()), previous, json.dumps(state), json.dumps(batch),))
            return batch


def main(argv=None):
    from engine import DATA_ROOT, ROOT

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=(*READY_ACTIONS, 'status', 'tick', 'serve'))
    parser.add_argument('--min-seconds', type=int, default=60)
    parser.add_argument('--max-seconds', type=int, default=120)
    args = parser.parse_args(argv)
    try:
        runtime = LocalRuntime(ROOT, DATA_ROOT, interval=(args.min_seconds, args.max_seconds))
        if args.action == 'serve':
            # Running the process is not consent to start generation. Control it separately.
            while True:
                batch = runtime.tick()
                if batch:
                    print(json.dumps(batch, ensure_ascii=False), flush=True)
                state = runtime.status()['state']
                if state == 'killed':
                    return
                time.sleep(1)
        result = runtime.status() if args.action == 'status' else (
            runtime.tick() if args.action == 'tick' else runtime.action(args.action))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, sqlite3.Error, OSError, RuntimeError) as exc:
        parser.exit(1, f'Lokaler Betrieb verweigert: {type(exc).__name__}: {exc}\n')
    except KeyboardInterrupt:
        return
