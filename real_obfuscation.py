"""Real, rate-limited HTTP obfuscation traffic generator using bundled personas."""
from __future__ import annotations

import random
import time
import urllib.parse
import urllib.request

import engine
from snapshot_updates import active_snapshot


def run_real_obfuscation(count: int = 5, *, delay_seconds: float = 0.6, timeout: int = 8) -> list[dict]:
    """Send real, rate-limited public informational HTTP GET requests for persona topics."""
    count = max(1, min(int(count), 20))
    snap = active_snapshot(engine.DATA_ROOT / '.snapshots')
    samples = engine.sample_local(engine.ROOT, engine.DATA_ROOT, count, snapshot=snap)
    results: list[dict] = []
    headers = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/128.0'}

    for idx, row in enumerate(samples):
        if idx and delay_seconds > 0:
            time.sleep(delay_seconds)
        topic = str(row.get('query', '')).strip()
        persona = str(row.get('persona', '')).strip()
        if not topic:
            continue
        encoded = urllib.parse.quote_plus(topic)
        url = f'https://de.wikipedia.org/w/api.php?action=opensearch&search={encoded}&limit=3&format=json'
        t0 = time.monotonic()
        try:
            req = urllib.request.Request(url, headers=headers, method='GET')
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                results.append({
                    'persona': persona,
                    'topic': topic,
                    'url': url,
                    'status': resp.status,
                    'bytes': len(data),
                    'elapsed_ms': int((time.monotonic() - t0) * 1000),
                    'ok': True,
                })
        except Exception as exc:
            results.append({
                'persona': persona,
                'topic': topic,
                'url': url,
                'status': 0,
                'bytes': 0,
                'elapsed_ms': int((time.monotonic() - t0) * 1000),
                'ok': False,
                'error': str(exc),
            })
    return results
