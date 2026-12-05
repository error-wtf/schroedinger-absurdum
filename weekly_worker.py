"""Generate bounded offline Gemma proposals for human review."""
import argparse
from contextlib import closing
from datetime import date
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
        connection.request('POST' if payload is not None else 'GET', endpoint,
                           json.dumps(payload).encode() if payload is not None else None,
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        body = response.read(1_000_001)
        if response.status != 200 or len(body) > 1_000_000:
            raise ValueError(f'Local model service failed ({response.status}).')
        return json.loads(body)
    finally:
        connection.close()


def verify_model(timeout):
    tags = call_ollama('/api/tags', timeout)
    model = next((entry for entry in tags.get('models', []) if entry.get('name') == MODEL), None)
    if not model or not model.get('digest'):
        raise ValueError(f'Installed local model required: {MODEL}')
    metadata = call_ollama('/api/show', timeout, {'model': MODEL})
    if metadata.get('remote_model') or metadata.get('remote_host'):
        raise ValueError('Remote-backed models are disabled.')
    return model['digest']


def candidate(persona, section, seed, timeout, words):
    payload = {
        'model': MODEL,
        'prompt': (
            f'Schreib auf Deutsch eine kurze fiktive Bastelszene und eine natürliche Bastelsuchidee '
            f'für die erfundene Figur {persona} im Themenbereich {section}. '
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
    row = json.loads(result['response'])
    if row.keys() != SCHEMA['properties'].keys():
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


def run(storage, corpus, limit, budget, timeout, adapter=candidate, probe=verify_model):
    storage.mkdir(parents=True, exist_ok=True)
    words = engine.deny_words()
    year, week, _ = date.today().isocalendar()
    edition = f'{year}-W{week:02}'
    deadline = time.monotonic() + budget
    examined = 0
    with closing(sqlite3.connect(storage / 'job.sqlite3', timeout=0)) as lock, lock:
        lock.execute('BEGIN IMMEDIATE')
        digest = probe(timeout)
        with closing(sqlite3.connect(storage / 'proposals.sqlite3')) as db:
            db.execute('''CREATE TABLE IF NOT EXISTS proposals(
                edition TEXT, persona TEXT, model TEXT, section TEXT, content TEXT,
                PRIMARY KEY (edition, persona, model))''')
            for folder in sorted(corpus.iterdir()):
                if examined >= limit or deadline - time.monotonic() < 1:
                    break
                if not folder.is_dir() or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', folder.name):
                    continue
                params = (edition, folder.name, digest)
                if db.execute('SELECT 1 FROM proposals WHERE edition=? AND persona=? AND model=?', params).fetchone():
                    continue
                old = (folder / 'queries.md')
                sections = {section for section, kind, value in engine.rows(old) if kind == 'topic'}
                section = next(iter(sorted(sections & SECTIONS)), 'basteln')
                examined += 1
                row = adapter(folder.name, section, year * 10000 + week * 100 + examined,
                              min(timeout, max(1, deadline - time.monotonic())), words)
                if any(engine.norm(value) == engine.norm(row['topic']) for _, _, value in engine.rows(old)):
                    continue
                with db:
                    db.execute('INSERT INTO proposals VALUES (?, ?, ?, ?, ?)',
                               (*params, section, json.dumps(row, ensure_ascii=False)))
            count = db.execute('SELECT count(*) FROM proposals WHERE edition=? AND model=?', (edition, digest)).fetchone()[0]
    return {'edition': edition, 'model_digest': digest, 'pending_review': count, 'externally_published': False}


def export(storage, corpus, edition, digest, output):
    """Combine reviewed proposals with the full seed in an unsigned data ZIP."""
    import snapshot_verify

    with closing(sqlite3.connect((storage / 'proposals.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        pending = {name: (section, json.loads(body)) for name, section, body in db.execute(
            'SELECT persona,section,content FROM proposals WHERE edition=? AND model=?', (edition, digest)
        )}
    if not pending:
        raise ValueError('No proposals for this edition and model.')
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
    args = parser.parse_args()
    snapshot = active_snapshot(engine.DATA_ROOT / '.snapshots')
    corpus = (snapshot or engine.ROOT) / 'personas'
    if args.command == 'generate':
        if not (1 <= args.limit <= 256 and 1 <= args.timeout <= 300 and 1 <= args.budget <= 3600):
            parser.error('Invalid local job limits.')
        result = run(args.storage, corpus, args.limit, args.budget, args.timeout)
    else:
        result = export(args.storage, corpus, args.edition, args.model_digest, args.output)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
