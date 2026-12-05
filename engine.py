#!/usr/bin/env python3
"""Local persona query planner with a confirmed browser handoff."""
import argparse, json, os, random, re, shutil, sqlite3, subprocess, sys, time, unicodedata, webbrowser
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get('SCHROEDINGER_DATA_DIR', ROOT))
INDEX_VERSION = 3
BROWSER_SECTION = "absurdes_basteln"
R=random.SystemRandom()
CAPS={'queries.md':10**9,'stories.md':200*10**6}
TYPES=['männlich','weiblich','KI','Tier','Trans-Mensch']

def norm(s): return unicodedata.normalize('NFKC',s).casefold()
def blocked(s,words):
    n=''.join(c for c in norm(s) if unicodedata.category(c) != 'Cf')
    return any(re.search(r'(?<!\w)'+re.escape(norm(w))+r'(?!\w)',n) for w in words)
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

def index(db, words, corpus=None, custom=None):
    # Stream Markdown, never load large files into RAM. Commit atomically.
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS fragments(id INTEGER PRIMARY KEY, persona TEXT, section TEXT, kind TEXT, value TEXT, UNIQUE(persona,section,kind,value))')
        db.execute('DELETE FROM fragments')
        folders = {p.name: p for p in (corpus or ROOT / 'personas').iterdir() if p.is_dir()}
        if custom and custom.is_dir():
            for folder in custom.iterdir():
                if folder.is_dir() and not folder.is_symlink() and folder.name not in folders:
                    folders[folder.name] = folder
        for p in sorted(folders.values()):
            if not p.is_dir(): continue
            for name,cap in CAPS.items():
                f=p/name
                if f.exists() and f.stat().st_size>cap: raise ValueError(f'{f}: size limit exceeded')
            f=p/'queries.md'
            if not f.exists(): continue
            batch=[]
            for section,kind,value in rows(f):
                if kind not in ('topic','modifier') or not value or len(value)>240 or blocked(value,words): continue
                batch.append((p.name,section,kind,value))
                if len(batch)>=4096:
                    db.executemany('INSERT OR IGNORE INTO fragments(persona,section,kind,value) VALUES(?,?,?,?)',batch);batch=[]
            db.executemany('INSERT OR IGNORE INTO fragments(persona,section,kind,value) VALUES(?,?,?,?)',batch)
        db.execute('CREATE INDEX IF NOT EXISTS fragment_group ON fragments(persona,kind,id)')
        db.execute('CREATE INDEX IF NOT EXISTS fragment_section ON fragments(persona,section,kind,id)')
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

def generate(db,words,previous=None):
    ps=[x[0] for x in db.execute('SELECT DISTINCT persona FROM fragments WHERE kind="topic"')]
    if not ps: raise RuntimeError('No valid topics; run reindex')
    for _ in range(30):
        persona=R.choice([p for p in ps if p!=previous] or ps)
        section,topic=pick(db,persona,'topic')
        mod=pick(db,persona,'modifier',section)
        query=' '.join([topic,mod[1]] if mod and R.random()<0.75 else [topic])
        if not blocked(query,words) and len(query)<=480:return {'persona':persona,'type':R.choice(TYPES),'section':section,'query':query}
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

def sample_local(resource_root, data_root, count=10, *, snapshot=None):
    """Entrypoint for native adapters that already have local seed resources."""
    from contextlib import closing

    data_root.mkdir(parents=True, exist_ok=True)
    words = deny_words(resource_root)
    results = []
    corpus_root = snapshot or resource_root
    index_root = snapshot or data_root
    with closing(sqlite3.connect(index_root / 'index.sqlite3', timeout=30)) as db:
        if db.execute('PRAGMA user_version').fetchone()[0] != INDEX_VERSION:
            index(db, words, corpus_root / 'personas', data_root / 'custom_personas')
        previous = None
        for _ in range(max(0, count)):
            candidate = generate(db, words, previous)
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
    if sys.argv[1:] == ['gui']:
        from desktop import main as gui_main

        gui_main()
        return
    if sys.argv[1:2] == ['benchmark']:
        from benchmark import main as benchmark_main

        benchmark_main(sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description='Suchideen lokal erzeugen. Forschungsmodus: benchmark.')
    parser.add_argument('mode', choices=['reindex', 'sample', 'loop', 'open'])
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

    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    snapshot = active_snapshot(args.snapshot_store)
    db_path = snapshot / 'index.sqlite3' if snapshot else DATA_ROOT / 'index.sqlite3'
    corpus = snapshot / 'personas' if snapshot else ROOT / 'personas'
    # Keep one persistent handoff limiter across corpus upgrades.
    db = sqlite3.connect(db_path, timeout=30)
    try:
        # Overwrite deleted index rows and flush old WAL pages after migration.
        db.execute('PRAGMA secure_delete=ON')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if args.mode == 'reindex' or version != INDEX_VERSION:
            index(db, words, corpus, DATA_ROOT / 'custom_personas')
            db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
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
                from contextlib import closing

                with closing(sqlite3.connect(DATA_ROOT / 'handoff.sqlite3', timeout=30)) as limiter:
                    reserve_external_search(limiter)
                open_search(base + urlencode({'q': phrase}))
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
    except KeyboardInterrupt:
        return
    finally:
        db.close()

if __name__ == '__main__':
    main()
