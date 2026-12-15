#!/usr/bin/env python3
"""Local persona query planner with a confirmed browser handoff."""
import argparse, json, os, random, re, shutil, sqlite3, subprocess, sys, time, unicodedata, webbrowser
from contextlib import closing, contextmanager
import hashlib
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get('SCHROEDINGER_DATA_DIR', ROOT))
INDEX_VERSION = 4
BROWSER_SECTION = "absurdes_basteln"
R=random.SystemRandom()
CAPS={'queries.md':10**9,'stories.md':200*10**6}
TYPES=['männlich','weiblich','KI','Tier','Trans-Mensch']

def norm(s): return unicodedata.normalize('NFKC',s).casefold()
_DENY_CACHE = {}
def _deny_re(words):
    key = tuple(words)
    pat = _DENY_CACHE.get(key)
    if pat is None and words:
        pat = re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(norm(w)) for w in words) + r')(?!\w)')
        _DENY_CACHE[key] = pat
    return pat
def blocked(s,words):
    if not words: return False
    pat = _deny_re(words)
    if pat is None: return False
    n=''.join(c for c in norm(s) if unicodedata.category(c) != 'Cf')
    return bool(pat.search(n))
def rows(path):
    with path.open(encoding='utf-8') as f:
        while line := f.readline(4097):
            if len(line) > 4096:
                while line and not line.endswith('\n'):
                    line = f.readline(4097)
                continue
            if not line.startswith('|'): continue
            parts=[x.strip() for x in line.strip().strip('|').split('|')]
            if len(parts)==3 and parts[0] not in ('section','---') and not parts[0].startswith('-'):
                yield parts

def indexed_folders(corpus, custom=None, federation=(), *, layers=()):
    folders = {}
    # First match wins across ordered sources; own edits take priority and immutable libraries stay separate.
    for layer in (custom, *layers, corpus, *federation):
        if layer is None or not layer.is_dir() or layer.is_symlink():
            continue
        for folder in sorted(layer.iterdir()):
            query = folder / 'queries.md'
            if folder.is_dir() and not folder.is_symlink() and query.is_file() and not query.is_symlink():
                folders.setdefault(folder.name.casefold(), folder)
    return list(folders.values())


def index(db, words, corpus=None, custom=None, federation=(), *, stamp=None, layers=()):
    # Stream Markdown, never load large files into RAM. Commit atomically.
    pat = _deny_re(words) if words else None
    db.execute('PRAGMA temp_store=MEMORY')
    db.execute('PRAGMA synchronous=OFF')
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS fragments(id INTEGER PRIMARY KEY, persona TEXT, section TEXT, kind TEXT, value TEXT, UNIQUE(persona,section,kind,value))')
        db.execute('DELETE FROM fragments')
        for p in sorted(indexed_folders(corpus or ROOT / 'personas', custom, federation, layers=layers)):
            if not p.is_dir(): continue
            for name,cap in CAPS.items():
                f=p/name
                if f.exists() and f.stat().st_size>cap: raise ValueError(f'{f}: size limit exceeded')
            f=p/'queries.md'
            if not f.exists(): continue
            batch=[]
            for section,kind,value in rows(f):
                if kind not in ('topic','modifier') or not value or len(value)>240: continue
                if pat is not None and pat.search(value.casefold()): continue
                batch.append((p.name,section,kind,value))
                if len(batch)>=4096:
                    db.executemany('INSERT OR IGNORE INTO fragments(persona,section,kind,value) VALUES(?,?,?,?)',batch);batch=[]
            db.executemany('INSERT OR IGNORE INTO fragments(persona,section,kind,value) VALUES(?,?,?,?)',batch)
        db.execute('CREATE INDEX IF NOT EXISTS fragment_group ON fragments(persona,kind,id)')
        db.execute('CREATE INDEX IF NOT EXISTS fragment_section ON fragments(persona,section,kind,id)')
        db.execute('CREATE TABLE IF NOT EXISTS index_stamp (id INTEGER PRIMARY KEY, digest TEXT)')
        db.execute('INSERT OR REPLACE INTO index_stamp VALUES (1, ?)', (stamp,))
        db.execute(f'PRAGMA user_version = {INDEX_VERSION}')

def pick(db, persona, kind, section=None):
    where = 'persona=? AND kind=?'
    args = [persona, kind]
    if section is not None:
        where += ' AND section=?'
        args.append(section)
    first, last = db.execute(
        'SELECT min(id), max(id) FROM fragments WHERE ' + where, args
    ).fetchone()
    if first is None:
        return None
    for _ in range(12):
        row = db.execute(
            'SELECT section,value FROM fragments WHERE id=? AND ' + where,
            [R.randint(first, last), *args],
        ).fetchone()
        if row:
            return row
    return db.execute(
        'SELECT section,value FROM fragments WHERE ' + where + ' ORDER BY random() LIMIT 1', args
    ).fetchone()

from collections import deque

_RECENT_TOPICS = deque(maxlen=2500)
_RECENT_QUERIES = deque(maxlen=4000)


def generate(db, words, previous=None, personas=None):
    ps = [x[0] for x in db.execute('SELECT DISTINCT persona FROM fragments WHERE kind="topic"')]
    if personas:
        allowed = {p.strip() for p in personas if p and p.strip()}
        filtered = [p for p in ps if p in allowed]
        if filtered:
            ps = filtered
    if not ps:
        raise RuntimeError('No valid topics; run reindex')
    fallback = None
    for _ in range(40):
        persona = R.choice([p for p in ps if p != previous] or ps)
        picked = pick(db, persona, 'topic')
        if not picked:
            continue
        section, topic = picked
        mod = pick(db, persona, 'modifier', section)
        if mod and R.random() < 0.8:
            query = f'{mod[1]}: {topic}' if R.random() < 0.25 else f'{topic} {mod[1]}'
        else:
            query = topic
        if blocked(query, words) or len(query) > 480:
            continue
        candidate = {'persona': persona, 'type': R.choice(TYPES), 'section': section, 'query': query}
        if fallback is None:
            fallback = candidate
        if topic not in _RECENT_TOPICS and query not in _RECENT_QUERIES:
            _RECENT_TOPICS.append(topic)
            _RECENT_QUERIES.append(query)
            return candidate
    if fallback is not None:
        _RECENT_QUERIES.append(fallback['query'])
        return fallback
    raise RuntimeError('No allowed query')
def browser_phrase(words):
    from observable import POOLS

    topics = [[phrase for phrase in pool if not blocked(phrase, words)] for pool in POOLS.values()]
    topics = [pool for pool in topics if pool]
    if not topics:
        raise SystemExit('Keine freigegebene Suche im gemeinsamen Korpus.')
    return R.choice(R.choice(topics))

def reserve_external_search(db):
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS external_limit (id INTEGER PRIMARY KEY, last REAL)')
        now = time.time()
        previous = db.execute('SELECT last FROM external_limit WHERE id=1').fetchone()
        if previous and now - previous[0] < 60:
            raise SystemExit('Zwischen zwei Browserübergaben müssen mindestens 60 Sekunden liegen.')
        db.execute('INSERT OR REPLACE INTO external_limit VALUES (1, ?)', (now,))

def open_search(url):
    from runtime_control import require_network_allowed

    require_network_allowed(DATA_ROOT)
    termux_opener = shutil.which('termux-open-url')
    try:
        if termux_opener:
            subprocess.run([termux_opener, url], check=True)
            return
        if webbrowser.open(url):
            return
    except (OSError, subprocess.SubprocessError, webbrowser.Error):
        pass
    raise SystemExit('Browser konnte nicht geöffnet werden. Suchlink: ' + url)

@contextmanager
def open_catalog(resource_root, data_root, *, snapshot=None, rebuild=False):
    from persona_sources import cached_folders
    from snapshot_manager import active_layers

    data_root.mkdir(parents=True, exist_ok=True)
    words = deny_words(resource_root)
    corpus = (snapshot or resource_root) / 'personas'
    custom = data_root / 'custom_personas'
    sources = cached_folders(data_root)
    layers = active_layers(data_root)
    fingerprint = []
    for p in indexed_folders(corpus, custom, sources, layers=layers):
        f = (p / 'queries.md').stat()
        fingerprint.append((str(p), f.st_size, f.st_mtime_ns, f.st_ino))
    stamp = hashlib.sha256(repr((words, fingerprint)).encode('utf-8')).hexdigest()
    # Derived user index is never written inside a signed snapshot.
    with closing(sqlite3.connect(data_root / 'index.sqlite3', timeout=30)) as db:
        db.execute('PRAGMA secure_delete=ON')
        if rebuild or db.execute('PRAGMA user_version').fetchone()[0] != INDEX_VERSION or (
            db.execute('SELECT digest FROM index_stamp WHERE id=1').fetchone() != (stamp,)
        ):
            index(db, words, corpus, custom, sources, stamp=stamp, layers=layers)
        yield db


def catalog_ids(resource_root, data_root, *, snapshot=None):
    with open_catalog(resource_root, data_root, snapshot=snapshot) as db:
        return [r[0] for r in db.execute("SELECT DISTINCT persona FROM fragments WHERE kind='topic' ORDER BY persona")]


def sample_local(resource_root, data_root, count=10, *, snapshot=None, personas=None):
    """Entrypoint for native adapters that already have local seed resources."""
    words = deny_words(resource_root)
    results = []
    with open_catalog(resource_root, data_root, snapshot=snapshot) as db:
        previous = None
        for _ in range(max(0, count)):
            candidate = generate(db, words, previous, personas=personas)
            previous = candidate['persona']
            results.append(candidate)
    return results


class StoryRotation:
    def __init__(self, path, rng):
        self.axes = json.loads(path.read_text(encoding='utf-8'))
        self.rng = rng
        self.frame = {}
        self.remaining = 0
        self.scene = 0

    def change(self, axis):
        choices = self.axes[axis]
        return self.rng.choice([value for value in choices if value != self.frame.get(axis)] or choices)

    def advance(self):
        self.frame['identity'] = self.change('identity')
        if not self.remaining:
            for axis in ('epoch', 'world', 'mode'):
                self.frame[axis] = self.change(axis)
            self.scene += 1
            self.remaining = self.rng.randint(2, 5)
        self.remaining -= 1
        return self.frame['identity'], {key: self.frame[key] for key in ('epoch', 'world', 'mode')} | {'scene': self.scene}


def deny_words(resource_root=ROOT):
    return [
        line.strip()
        for line in (resource_root / 'denylist.txt').read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]

def main():
    if sys.argv[1:] == ['--version']:
        from version import VERSION

        print(VERSION)
        return
    if sys.argv[1:2] == ['snapshots']:
        from snapshot_cli import main as snapshots_main
        snapshots_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ['runtime']:
        from runtime_control import main as runtime_main

        runtime_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ['gui']:
        try:
            from qt_app import main as gui_main
        except ImportError:
            from desktop import main as gui_main

        gui_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ['service']:
        from autopilot import run_multi_account_service
        once = '--once' in sys.argv[2:]
        run_multi_account_service(once=once)
        return
    if sys.argv[1:2] == ['benchmark']:
        from benchmark import main as benchmark_main

        benchmark_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ['lab']:
        from privacy_lab import main as lab_main
        lab_main(sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description='Suchideen lokal erzeugen. Forschungsmodus: benchmark.')
    parser.add_argument('mode', choices=['reindex', 'catalog', 'sample', 'loop', 'open'])
    parser.add_argument('--count', type=int, default=10)
    parser.add_argument('--engine', choices=['google', 'duckduckgo'], default='duckduckgo')
    parser.add_argument('--allow-external', action='store_true')
    parser.add_argument('--story', action='store_true', help='Lokale Story-Achsen hinzufügen.')
    parser.add_argument('--snapshot-store', type=Path, default=DATA_ROOT / '.snapshots')
    args = parser.parse_args()
    if args.mode == 'open' and not args.allow_external:
        parser.error('Eine einzelne Browserübergabe erfordert --allow-external.')
    words = deny_words()
    from snapshot_updates import active_snapshot
    if args.mode == 'open':
        from runtime_control import require_network_allowed

        try:
            require_network_allowed(DATA_ROOT)
        except ValueError as exc:
            parser.error(str(exc))

    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    snapshot = active_snapshot(args.snapshot_store)
    if args.mode == 'catalog':
        print(json.dumps(catalog_ids(ROOT, DATA_ROOT, snapshot=snapshot)))
        return
    with open_catalog(ROOT, DATA_ROOT, snapshot=snapshot, rebuild=args.mode == 'reindex') as db:
        if args.mode == 'reindex':
            return

        if args.mode == 'open':
            phrase = browser_phrase(words)
            print(phrase, flush=True)
            if input('Diesen Text einmal an die Suchmaschine senden? [j/N] ').strip().lower() == 'j':
                base = {
                    'google': 'https://www.google.com/search?',
                    'duckduckgo': 'https://duckduckgo.com/?',
                }[args.engine]
                with closing(sqlite3.connect(DATA_ROOT / 'handoff.sqlite3', timeout=30)) as limiter:
                    reserve_external_search(limiter)
                try:
                    open_search(base + urlencode({'q': phrase}))
                except ValueError as exc:
                    parser.error(str(exc))
            return

        previous = None
        story = StoryRotation(ROOT / 'persona_axes.json', R) if args.story else None

        def emit():
            nonlocal previous
            candidate = generate(db, words, previous)
            previous = candidate['persona']
            if story:
                candidate['type'], candidate['story'] = story.advance()
            print(json.dumps(candidate, ensure_ascii=False), flush=True)

        if args.mode == 'sample':
            for _ in range(max(0, args.count)):
                emit()
        else:
            while True:
                time.sleep(R.uniform(60, 120))
                emit()
                emit()

if __name__ == '__main__':
    main()
