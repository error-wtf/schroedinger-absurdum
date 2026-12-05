"""Generate bounded offline Gemma proposals; review is required before export."""
import argparse
from contextlib import closing
from datetime import date
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import time
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile

import engine
from runtime_control import require_network_allowed
from snapshot_updates import active_snapshot

MODEL = 'gemma4:12b'
SECTIONS = frozenset({'kunst', 'tiere', 'mathe', 'physik', 'basteln', 'absurdes_basteln'})
SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['topic', 'story'],
    'properties': {
        'topic': {'type': 'string', 'minLength': 12, 'maxLength': 160},
        'story': {'type': 'string', 'minLength': 30, 'maxLength': 400},
    },
}


def call_ollama(endpoint, timeout, payload=None):
    port = int(os.environ.get('SCHROEDINGER_OLLAMA_PORT', '11434'))
    if not 1 <= port <= 65535:
        raise ValueError('Invalid local Ollama port.')
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        require_network_allowed()
        connection.request('POST' if payload is not None else 'GET', endpoint,
                           json.dumps(payload).encode() if payload is not None else None,
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        body = response.read(1_000_001)
        if response.status != 200 or len(body) > 1_000_000:
            # Report only a recognized machine code, not arbitrary response text.
            code = ''
            try:
                value = json.loads(body).get('code', '')
                if value in {'gpu_budget', 'gpu_lease_busy', 'gpu_desktop_reserve'}:
                    code = f'; {value}'
            except (ValueError, AttributeError):
                pass
            raise ValueError(f'Local model service failed ({response.status}{code}).')
        return json.loads(body)
    finally:
        connection.close()


def verify_model(timeout):
    started = time.monotonic()
    tags = call_ollama('/api/tags', timeout)
    model = next((entry for entry in tags.get('models', []) if entry.get('name') == MODEL), None)
    if not model or not model.get('digest'):
        raise ValueError(f'Installed local model required: {MODEL}')
    remaining = timeout - (time.monotonic() - started)
    if remaining <= 0:
        raise TimeoutError('Model metadata deadline exhausted.')
    metadata = call_ollama('/api/show', remaining, {'model': MODEL})
    if metadata.get('remote_model') or metadata.get('remote_host'):
        raise ValueError('Remote-backed models are disabled.')
    return model['digest']


def validate_row(row, words):
    if not isinstance(row, dict) or row.keys() != SCHEMA['properties'].keys():
        raise ValueError('Unexpected proposal schema.')
    for field, info in SCHEMA['properties'].items():
        value = row[field]
        if (
            not isinstance(value, str) or not info['minLength'] <= len(value) <= info['maxLength']
            or any(unicodedata.category(char).startswith('C') for char in value)
            or re.search(r'[|<>@/]|https?:|www\.|\d{3,}', value, re.I)
            or engine.blocked(value, words)
        ):
            raise ValueError(f'Invalid proposal field: {field}.')
    return row


def candidate(persona, section, seed, timeout, words):
    payload = {
        'model': MODEL,
        'prompt': (
            'Schreib auf Deutsch zwei verschiedene, eigenständige Texte im JSON-Format. '
            f'Figur: {persona}. Thema: {section.replace("_", " ")}. '
            'topic: eine konkrete natürliche Bastelsuchidee, nicht den Themennamen wiederholen, '
            'höchstens 90 Zeichen. story: genau zwei kurze, vollständige fiktive Sätze, höchstens 250 Zeichen. '
            'Beende die Story mit einem Punkt. '
            'Nur Papier, Stoffreste, Mathematik, Tiere, Astronomie oder ungefährliche Handarbeiten. '
            'Die Figur lehnt Konsumdruck und Manipulation ab. Keine realen persönlichen Daten, '
            'Adressen, URLs, Behördenbehauptungen, sensiblen Merkmale oder Kaufabsichten. '
            'Keine Waffen, Schadstoffe, Rauschmittel oder technischen Angriffe.'
        ),
        'format': SCHEMA, 'stream': False, 'think': False, 'keep_alive': '2m',
        'options': {'num_ctx': 2048, 'num_predict': 210, 'seed': seed, 'temperature': 0.6},
    }
    result = call_ollama('/api/generate', timeout, payload)
    if not result.get('done') or result.get('done_reason') == 'length':
        raise ValueError('Incomplete model response.')
    return validate_row(json.loads(result['response']), words)


def content_hash(content):
    row = validate_row(json.loads(content), engine.deny_words())
    return hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def run(storage, corpus, limit, budget, timeout, adapter=candidate, probe=verify_model):
    if not 0 <= limit <= 256 or budget <= 0 or timeout <= 0:
        raise ValueError('Invalid worker limits.')
    storage.mkdir(parents=True, exist_ok=True)
    words = engine.deny_words()
    year, week, _ = date.today().isocalendar()
    edition = f'{year}-W{week:02}'
    deadline = time.monotonic() + budget
    examined = duplicates = skipped = 0
    with closing(sqlite3.connect(storage / 'job.sqlite3', timeout=0)) as lock, lock:
        lock.execute('BEGIN IMMEDIATE')
        digest = probe(min(timeout, max(0.01, deadline - time.monotonic())))
        with closing(sqlite3.connect(storage / 'proposals.sqlite3')) as db:
            db.execute('''CREATE TABLE IF NOT EXISTS proposals(
                edition TEXT, persona TEXT, model TEXT, section TEXT, content TEXT,
                PRIMARY KEY (edition, persona, model))''')
            db.execute('''CREATE TABLE IF NOT EXISTS reviews(
                edition TEXT, persona TEXT, model TEXT, content_hash TEXT,
                approved INTEGER, reviewer TEXT, reason TEXT, created REAL,
                PRIMARY KEY (edition, persona, model))''')
            for folder in sorted(corpus.iterdir()):
                if examined >= limit or deadline - time.monotonic() < 0.01:
                    break
                if not folder.is_dir() or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', folder.name):
                    continue
                params = (edition, folder.name, digest)
                if db.execute('SELECT 1 FROM proposals WHERE edition=? AND persona=? AND model=?', params).fetchone():
                    skipped += 1
                    continue
                old = folder / 'queries.md'
                sections = {section for section, kind, value in engine.rows(old) if kind == 'topic'}
                section = next(iter(sorted(sections & SECTIONS)), 'basteln')
                examined += 1
                seed = int.from_bytes(hashlib.sha256(f'{edition}:{folder.name}'.encode()).digest()[:4], 'big')
                row = validate_row(adapter(folder.name, section, seed,
                              min(timeout, max(0.01, deadline - time.monotonic())), words), words)
                encoded = json.dumps(row, ensure_ascii=False, sort_keys=True)
                if any(json.dumps(json.loads(old_row[0]), ensure_ascii=False, sort_keys=True) == encoded
                       for old_row in db.execute('SELECT content FROM proposals')):
                    duplicates += 1
                    continue
                if any(engine.norm(value) == engine.norm(row['topic']) for _, _, value in engine.rows(old)):
                    duplicates += 1
                    continue
                with db:
                    db.execute('INSERT INTO proposals VALUES (?, ?, ?, ?, ?)', (*params, section, encoded))
            count = db.execute('SELECT count(*) FROM proposals WHERE edition=? AND model=?', (edition, digest)).fetchone()[0]
    return {'edition': edition, 'model_digest': digest, 'pending_review': count,
            'duplicate_content': duplicates, 'duplicates_skipped': skipped,
            'status': 'budget_exhausted' if time.monotonic() >= deadline else 'complete',
            'externally_published': False}


def review(storage, edition, digest, persona, approved, reviewer, reason):
    """Private maintainer action, bound to exact validated content; never publication."""
    if not reviewer.strip() or not reason.strip():
        raise ValueError('Review needs an identified reviewer and an explicit reason.')
    with closing(sqlite3.connect(storage / 'job.sqlite3', timeout=0)) as lock, lock:
        lock.execute('BEGIN IMMEDIATE')
        with closing(sqlite3.connect(storage / 'proposals.sqlite3')) as db, db:
            row = db.execute('SELECT content FROM proposals WHERE edition=? AND persona=? AND model=?',
                             (edition, persona, digest)).fetchone()
            if row is None:
                raise ValueError('No matching proposal.')
            fingerprint = content_hash(row[0])
            db.execute('INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?,?,?)',
                       (edition, persona, digest, fingerprint, int(approved), reviewer.strip(), reason.strip(), time.time()))
    return {'persona': persona, 'approved': bool(approved), 'content_hash': fingerprint, 'published': False}


def supervise(storage):
    """Read-only Hermes supervision; schema validity is not editorial approval."""
    with closing(sqlite3.connect((storage / 'proposals.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        proposals = db.execute('SELECT edition,persona,model,content FROM proposals ORDER BY edition,persona,model').fetchall()
        reviews = {r[:3]: r[3:] for r in db.execute('SELECT edition,persona,model,content_hash,approved FROM reviews')}
    counts = {'approved': 0, 'rejected': 0, 'awaiting_review': 0, 'invalid': 0}
    for edition, persona, digest, content in proposals:
        try:
            fingerprint = content_hash(content)
        except (ValueError, TypeError, KeyError):
            counts['invalid'] += 1
            continue
        record = reviews.get((edition, persona, digest))
        if record and record[0] == fingerprint:
            counts['approved' if record[1] else 'rejected'] += 1
        else:
            counts['awaiting_review'] += 1
    return {'total': len(proposals), **counts, 'automatic_promotion': False, 'published': False}


def export(storage, corpus, edition, digest, output, *, personas=()):
    """Combine content-bound approved proposals with seed in an UNSIGNED candidate."""
    import snapshot_verify
    with closing(sqlite3.connect((storage / 'proposals.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        pending = {name: (section, json.loads(body)) for name, section, body in db.execute(
            'SELECT persona,section,content FROM proposals WHERE edition=? AND model=?', (edition, digest))}
        try:
            reviews = dict(db.execute('SELECT persona,content_hash FROM reviews WHERE edition=? AND model=? AND approved=1', (edition, digest)))
        except sqlite3.OperationalError:
            reviews = {}
    if personas:
        if set(personas) - pending.keys():
            raise ValueError('The selected persona has no proposal for this edition and model.')
        pending = {name: proposal for name, proposal in pending.items() if name in personas}
    if not pending:
        raise ValueError('No proposals for this edition and model.')
    if any(reviews.get(persona) != content_hash(json.dumps(row, ensure_ascii=False))
           for persona, (section, row) in pending.items()):
        raise ValueError('Every exported proposal requires a content-bound maintainer review.')
    with ZipFile(output, 'x', compression=ZIP_DEFLATED) as archive:
        for folder in sorted(corpus.iterdir()):
            if not folder.is_dir():
                continue
            for name in sorted(snapshot_verify.CAP):
                path = folder / name
                additions = pending.get(folder.name)
                if additions and name != 'bio.md':
                    section, row = additions
                    tail = (f"\n|{section}|topic|{row['topic']}|\n" if name == 'queries.md'
                            else f"\n\n## {edition}\n\n{row['story']}\n")
                    with path.open('rb') as original, archive.open(f'personas/{folder.name}/{name}', 'w', force_zip64=True) as target:
                        import shutil
                        shutil.copyfileobj(original, target, 65536)
                        target.write(tail.encode('utf-8'))
                else:
                    archive.write(path, f'personas/{folder.name}/{name}')
    return snapshot_verify.verify(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--storage', type=Path, default=engine.DATA_ROOT / '.maintenance')
    commands = parser.add_subparsers(dest='command', required=True)
    generate = commands.add_parser('generate')
    generate.add_argument('--limit', type=int, default=48)
    generate.add_argument('--budget', type=int, default=1200)
    generate.add_argument('--timeout', type=int, default=90)
    prepare = commands.add_parser('export')
    prepare.add_argument('edition')
    prepare.add_argument('model_digest')
    prepare.add_argument('output', type=Path)
    prepare.add_argument('--reviewed', action='store_true', required=True)
    prepare.add_argument('--persona', action='append', default=[])
    decision = commands.add_parser('review', help='Private Hermes/maintainer decision, no publication')
    decision.add_argument('edition')
    decision.add_argument('model_digest')
    decision.add_argument('persona')
    decision.add_argument('--decision', choices=['approve', 'reject'], required=True)
    decision.add_argument('--reviewer', required=True)
    decision.add_argument('--reason', required=True)
    commands.add_parser('supervise', help='Read-only checkpoint/review summary')
    args = parser.parse_args()
    snapshot = active_snapshot(engine.DATA_ROOT / '.snapshots')
    corpus = (snapshot or engine.ROOT) / 'personas'
    if args.command == 'generate':
        if not (1 <= args.limit <= 256 and 1 <= args.timeout <= 300 and 1 <= args.budget <= 3600):
            parser.error('Invalid local job limits.')
        result = run(args.storage, corpus, args.limit, args.budget, args.timeout)
    elif args.command == 'review':
        result = review(args.storage, args.edition, args.model_digest, args.persona,
                        args.decision == 'approve', args.reviewer, args.reason)
    elif args.command == 'supervise':
        result = supervise(args.storage)
    else:
        result = export(args.storage, corpus, args.edition, args.model_digest, args.output, personas=args.persona)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
