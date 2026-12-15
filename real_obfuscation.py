"""Real, rate-limited HTTP obfuscation traffic generator using bundled personas."""
from __future__ import annotations

import time
import urllib.parse
import urllib.request

import engine
from snapshot_updates import active_snapshot

# Real Google endpoints with automatic per-host 429 cooldown (never bypasses CAPTCHAs).
ENDPOINTS = (
    ('google_suggest', 'https://www.google.com/complete/search?client=chrome&q={q}'),
    ('google_news', 'https://news.google.com/rss/search?q={q}&hl=de&gl=DE&ceid=DE:de'),
    ('google_news_en', 'https://news.google.com/rss/search?q={q}&hl=en&gl=US&ceid=US:en'),
)
_COOLDOWN_UNTIL: dict[str, float] = {}


def run_real_obfuscation(
    count: int = 2, *, delay_seconds: float = 2.0, timeout: int = 8, personas: list[str] | None = None
) -> list[dict]:
    """Send real, rate-limited Google informational HTTP GET requests for persona topics."""
    count = max(1, min(int(count), 10))
    snap = active_snapshot(engine.DATA_ROOT / '.snapshots')
    samples = engine.sample_local(engine.ROOT, engine.DATA_ROOT, count, snapshot=snap, personas=personas)
    results: list[dict] = []
    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept-Language': 'de-DE,de;q=0.9,en;q=0.8',
    }

    now = time.monotonic()
    available = [(name, tmpl) for name, tmpl in ENDPOINTS if _COOLDOWN_UNTIL.get(name, 0) <= now]
    if not available:
        available = [ENDPOINTS[0]]

    for idx, row in enumerate(samples):
        if idx and delay_seconds > 0:
            time.sleep(delay_seconds)
        topic = str(row.get('query', '')).strip()
        persona = str(row.get('persona', '')).strip()
        if not topic:
            continue
        ep_name, tmpl = available[idx % len(available)]
        encoded = urllib.parse.quote_plus(topic)
        url = tmpl.format(q=encoded)
        t0 = time.monotonic()
        try:
            req = urllib.request.Request(url, headers=headers, method='GET')
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                results.append({
                    'persona': persona,
                    'topic': topic,
                    'provider': ep_name,
                    'url': url,
                    'status': resp.status,
                    'bytes': len(data),
                    'elapsed_ms': int((time.monotonic() - t0) * 1000),
                    'ok': True,
                })
        except Exception as exc:
            if '429' in str(exc):
                _COOLDOWN_UNTIL[ep_name] = time.monotonic() + 600.0
            results.append({
                'persona': persona,
                'topic': topic,
                'provider': ep_name,
                'url': url,
                'status': 0,
                'bytes': 0,
                'elapsed_ms': int((time.monotonic() - t0) * 1000),
                'ok': False,
                'error': str(exc),
            })
    return results


class ObfuscationLoop:
    """Continuous background persona HTTP obfuscation loop with respectful pacing."""

    def __init__(self) -> None:
        import threading
        self._threading = threading
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.running = False
        self.total_sent = 0
        self.last_batch: list[dict] = []

    def start(self, interval_seconds: float = 15.0, batch_size: int = 2, on_batch=None, personas: list[str] | None = None) -> dict:
        if self.running:
            return {'running': True, 'total_sent': self.total_sent}
        self._stop.clear()
        self.running = True
        wait_s = max(5.0, float(interval_seconds))

        def _run():
            while not self._stop.is_set():
                try:
                    rows = run_real_obfuscation(count=batch_size, delay_seconds=1.5, personas=personas)
                    self.last_batch = rows
                    self.total_sent += sum(1 for r in rows if r.get('ok'))
                    if on_batch:
                        on_batch(rows, self.total_sent)
                except Exception:
                    pass
                if self._stop.wait(wait_s):
                    break
            self.running = False

        self._thread = self._threading.Thread(target=_run, daemon=True)
        self._thread.start()
        return {'running': True, 'interval_seconds': wait_s}

    def stop(self) -> dict:
        self._stop.set()
        self.running = False
        return {'running': False, 'total_sent': self.total_sent}


OBFUSCATION_LOOP = ObfuscationLoop()
