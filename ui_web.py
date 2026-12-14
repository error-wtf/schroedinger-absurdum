"""Modern, zero-dependency local Web App UI for SCHRÖDINGER ABSURDUM.

Serves strictly on 127.0.0.1 with a per-session bearer token and opens in a
native frameless Chromium/Edge/Brave --app window (or system browser), falling
back to Tkinter desktop.py if no browser is available.
"""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import subprocess
import sys
import threading
from urllib.parse import parse_qs, urlparse
import webbrowser

import autopilot
import data_rights as gdpr_templates
import data_rights_center as center
import engine
import privacy_lab
from platform_support import detect_platform
from shield_setup import DNS_CHOICES, dns_plan
from snapshot_updates import active_snapshot

ROOT = Path(__file__).resolve().parent


def _app_html(token: str) -> str:
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SCHRÖDINGER ABSURDUM — WHO ARE YOU?</title>
<link rel="icon" type="image/png" href="/assets/who-are-you.png">
<style>
  :root {{
    --bg: #0f1411;
    --surface: #171f1a;
    --surface-2: #1f2a23;
    --border: #2d3b32;
    --text: #edf2eb;
    --muted: #9eb0a3;
    --accent: #c8f282;
    --accent-ink: #10190d;
    --danger: #ff7b72;
    --warn: #f2cc60;
    --ok: #7ee787;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  .shell {{ display: grid; grid-template-columns: 270px 1fr; min-height: 100vh; }}
  .sidebar {{
    background: var(--surface); border-right: 1px solid var(--border);
    padding: 22px 16px; display: flex; flex-direction: column; gap: 8px;
  }}
  .brand {{ display: flex; align-items: center; gap: 12px; padding: 4px 6px 16px; border-bottom: 1px solid var(--border); }}
  .brand img {{ width: 42px; height: 42px; border-radius: 10px; object-fit: cover; }}
  .brand h1 {{ font-size: 15px; margin: 0; color: var(--accent); letter-spacing: .4px; }}
  .brand small {{ color: var(--muted); font-size: 11px; display: block; }}
  .nav-btn {{
    width: 100%; text-align: left; background: transparent; color: var(--text);
    border: 1px solid transparent; border-radius: 10px; padding: 11px 12px;
    cursor: pointer; font-size: 14px; transition: .15s;
  }}
  .nav-btn:hover {{ background: var(--surface-2); }}
  .nav-btn.active {{ background: var(--surface-2); border-color: var(--accent); color: var(--accent); font-weight: 600; }}
  .nav-btn span {{ display: block; font-size: 11px; color: var(--muted); font-weight: 400; margin-top: 2px; }}
  .main {{ padding: 28px 34px; max-width: 1080px; }}
  .hero {{
    background: linear-gradient(135deg, #1b261e, #141b16); border: 1px solid var(--border);
    border-radius: 16px; padding: 22px 24px; margin-bottom: 22px;
    display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
  }}
  .hero h2 {{ margin: 0 0 6px; font-size: 22px; color: var(--accent); }}
  .hero p {{ margin: 0; color: var(--muted); font-size: 14px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; margin-bottom: 20px; }}
  .card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 18px;
  }}
  .card h3 {{ margin: 0 0 8px; font-size: 16px; }}
  .card p {{ margin: 0 0 12px; font-size: 13px; color: var(--muted); }}
  .btn {{
    background: var(--accent); color: var(--accent-ink); border: none; border-radius: 10px;
    padding: 10px 16px; font-weight: 600; font-size: 13px; cursor: pointer;
  }}
  .btn:hover {{ filter: brightness(1.06); }}
  .btn.secondary {{ background: var(--surface-2); color: var(--text); border: 1px solid var(--border); }}
  .btn.danger {{ background: #3b1d1d; color: #ffb4ae; border: 1px solid #6b2b2b; }}
  .row {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }}
  input, select, textarea {{
    width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; font-size: 14px; margin-bottom: 10px;
  }}
  label {{ display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }}
  .pill {{
    display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px;
    background: var(--surface-2); border: 1px solid var(--border); color: var(--accent);
  }}
  .pill.ok {{ color: var(--ok); }}
  .pill.warn {{ color: var(--warn); }}
  .pill.bad {{ color: var(--danger); }}
  pre {{
    background: var(--bg); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px; font-size: 12px; overflow: auto; max-height: 360px; white-space: pre-wrap;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  .tab {{ display: none; }}
  .tab.active {{ display: block; }}
  .toast {{
    position: fixed; bottom: 20px; right: 20px; background: var(--surface-2); color: var(--text);
    border: 1px solid var(--accent); border-radius: 12px; padding: 12px 16px; font-size: 13px;
    display: none; max-width: 420px; box-shadow: 0 12px 30px rgba(0,0,0,.45);
  }}
</style>
</head>
<body>
<div class="shell">
  <aside class="sidebar">
    <div class="brand">
      <img src="/assets/who-are-you.png" alt="WHO ARE YOU?">
      <div>
        <h1>SCHRÖDINGER</h1>
        <small>WHO ARE YOU? · ERROR.WTF</small>
      </div>
    </div>
    <button class="nav-btn active" onclick="showTab('home', this)">
      0. Express-Start
      <span>Alles mit einem Klick einrichten</span>
    </button>
    <button class="nav-btn" onclick="showTab('prevention', this)">
      1. Prevention
      <span>DNS &amp; Tracking-Schutz</span>
    </button>
    <button class="nav-btn" onclick="showTab('obfuscation', this)">
      2. Obfuscation
      <span>48 Personas &amp; Isolierter Browser</span>
    </button>
    <button class="nav-btn" onclick="showTab('erasure', this)">
      3. &amp; 4. Erasure &amp; Enforcement
      <span>EU-Broker, DSGVO &amp; Nachweise</span>
    </button>
    <button class="nav-btn" onclick="showTab('lab', this)">
      Privacy Lab
      <span>Metriken &amp; Verdünnungsmodell</span>
    </button>
    <div style="margin-top:auto; padding:10px 6px; font-size:11px; color:var(--muted);">
      Lokal &amp; offline-fähig.<br>Nichts wird ohne deine Freigabe gesendet.
    </div>
  </aside>

  <main class="main">
    <section id="tab-home" class="tab active">
      <div class="hero">
        <div>
          <h2>VOLLAUTOMATIK · 4-Säulen-Autopilot</h2>
          <p>Ein Klick richtet Prevention, Obfuscation, EU-Datenbroker-Löschung &amp; Fristenüberwachung automatisch ein.</p>
        </div>
        <div class="row">
          <button class="btn" onclick="startAutopilot()">AUTOPILOT STARTEN</button>
          <button class="btn danger" onclick="stopAutopilot()">Stopp</button>
        </div>
      </div>
      <div class="grid">
        <div class="card">
          <h3>Optionale Angaben (nur für Löschanfragen)</h3>
          <label>Name (für DSGVO-Anträge)</label>
          <input id="auto-name" placeholder="Optional: Max Mustermann">
          <label>E-Mail (für Antworten / Versand)</label>
          <input id="auto-email" placeholder="Optional: max@example.org">
          <label>App-Passwort (optional, nur im RAM für SMTP/IMAP)</label>
          <input id="auto-pass" type="password" placeholder="Optional: niemals gespeichert">
        </div>
        <div class="card">
          <h3>Automatik-Optionen</h3>
          <label style="display:flex;gap:8px;align-items:center;color:var(--text);margin:8px 0">
            <input type="checkbox" id="opt-browser" checked style="width:auto;margin:0"> Isolierten Browser automatisch starten
          </label>
          <label style="display:flex;gap:8px;align-items:center;color:var(--text);margin:8px 0">
            <input type="checkbox" id="opt-send" style="width:auto;margin:0"> Genehmigte Entwürfe automatisch per SMTP senden
          </label>
          <label style="display:flex;gap:8px;align-items:center;color:var(--text);margin:8px 0">
            <input type="checkbox" id="opt-imap" style="width:auto;margin:0"> Antworten automatisch per Read-Only IMAP prüfen
          </label>
          <label style="display:flex;gap:8px;align-items:center;color:var(--text);margin:8px 0">
            <input type="checkbox" id="opt-daemon" checked style="width:auto;margin:0"> Hintergrund-Überwachung (Fristen &amp; Erinnerungen)
          </label>
          <label>DNS-Profil</label>
          <select id="auto-dns">
            <option value="adguard-public">AdGuard DNS (Standard)</option>
            <option value="adguard-family">AdGuard Family Protection</option>
            <option value="keep">System-DNS beibehalten</option>
          </select>
        </div>
      </div>
      <div class="card">
        <h3>Live-Status (Autopilot &amp; alle 4 Säulen)</h3>
        <pre id="home-status">Lade Status...</pre>
      </div>
    </section>

    <section id="tab-prevention" class="tab">
      <div class="hero">
        <div>
          <h2>1. PREVENTION — Tracking &amp; Telemetrie stoppen</h2>
          <p>Wähle ein DNS-Profil. Du behältst jederzeit die volle Kontrolle über dein System.</p>
        </div>
      </div>
      <div class="card">
        <label for="dns-choice">DNS-Option wählen</label>
        <select id="dns-choice">
          <option value="adguard-public">AdGuard DNS (Standard — blockiert Werbung &amp; Tracker)</option>
          <option value="adguard-family">AdGuard Family Protection (inkl. Jugendschutz)</option>
          <option value="custom">Eigener DNS / Pi-hole / AdGuard Home</option>
          <option value="keep">Bestehenden DNS unverändert beibehalten</option>
        </select>
        <div id="custom-dns-fields" style="display:none">
          <label>Primärer DNS (IP)</label>
          <input id="dns-primary" placeholder="z.B. 192.168.1.2">
        </div>
        <div class="row">
          <button class="btn" onclick="previewDns()">Plan prüfen</button>
          <button class="btn secondary" onclick="applyDns()">Auf System anwenden (OS-Freigabe)</button>
        </div>
        <pre id="dns-output" style="margin-top:14px">Wähle oben ein Profil und klicke auf „Plan prüfen“.</pre>
      </div>
    </section>

    <section id="tab-obfuscation" class="tab">
      <div class="hero">
        <div>
          <h2>2. OBFUSCATION — Profilbildung erschweren</h2>
          <p>48 lokale Starter-Personas und getrennte Browserprofile ohne Cookies.</p>
        </div>
        <div class="row">
          <button class="btn" onclick="loadPersonas()">Neue Persona-Stichprobe</button>
          <button class="btn secondary" onclick="launchIsolatedBrowser()">Isolierter Browser</button>
        </div>
      </div>
      <div class="card">
        <h3>Aktive Persona-Fragmente</h3>
        <pre id="persona-output">Klicke auf „Neue Persona-Stichprobe“.</pre>
      </div>
    </section>

    <section id="tab-erasure" class="tab">
      <div class="hero">
        <div>
          <h2>3. &amp; 4. ERASURE &amp; ENFORCEMENT — Data Rights Center</h2>
          <p>Strikt getrennt von Personas. Entwürfe bleiben lokal bis zu deiner ausdrücklichen Freigabe.</p>
        </div>
        <button class="btn secondary" onclick="downloadEvidence()">Nachweis-ZIP herunterladen</button>
      </div>

      <div class="grid">
        <div class="card">
          <h3>Schritt A: Dein Datenschutz-Profil (minimal)</h3>
          <label>Vollständiger Name</label>
          <input id="prof-name" placeholder="Max Mustermann">
          <label>E-Mail-Adresse (oder separates Datenschutz-Postfach)</label>
          <input id="prof-email" placeholder="max@example.org">
          <label>Rechtsraum</label>
          <select id="prof-place">
            <option value="eu">EU / EWR (DSGVO)</option>
            <option value="uk">Vereinigtes Königreich (UK GDPR)</option>
            <option value="switzerland">Schweiz (FADP)</option>
            <option value="california">Kalifornien (CCPA)</option>
          </select>
          <button class="btn" onclick="saveProfileAndDraft()">Speichern &amp; Top-10 EU-Entwürfe erstellen</button>
        </div>

        <div class="card">
          <h3>Schritt B: DSGVO-Einzelantrag (Art. 15–77)</h3>
          <label>Antragstyp</label>
          <select id="gdpr-action">
            <option value="auskunft">Auskunft (Art. 15 DSGVO)</option>
            <option value="loeschung">Löschung (Art. 17 DSGVO)</option>
            <option value="widerspruch-werbung">Widerspruch Direktwerbung (Art. 21 DSGVO)</option>
            <option value="berichtigung">Berichtigung (Art. 16 DSGVO)</option>
            <option value="einschraenkung">Einschränkung (Art. 18 DSGVO)</option>
            <option value="empfaenger-mitteilung">Empfängerbenachrichtigung (Art. 19 DSGVO)</option>
            <option value="beschwerde">Beschwerde Aufsichtsbehörde (Art. 77 DSGVO)</option>
          </select>
          <label>Empfänger / Unternehmen</label>
          <input id="gdpr-recipient" placeholder="z.B. Acxiom Deutschland GmbH">
          <label>Datenschutz-E-Mail (optional)</label>
          <input id="gdpr-email" placeholder="datenschutz@unternehmen.de">
          <button class="btn" onclick="createGdprCase()">Entwurf lokal anlegen</button>
        </div>
      </div>

      <div class="card" style="margin-bottom:16px">
        <div class="row" style="justify-content:space-between; margin-bottom:10px">
          <h3 style="margin:0">Laufende Fälle &amp; Fristen</h3>
          <div class="row">
            <button class="btn secondary" onclick="createReminders()">Erinnerungen prüfen</button>
            <button class="btn secondary" onclick="refreshCases()">Aktualisieren</button>
          </div>
        </div>
        <table>
          <thead><tr><th>Referenz</th><th>Empfänger</th><th>Aktion</th><th>Status</th><th>Aktionen</th></tr></thead>
          <tbody id="cases-body"></tbody>
        </table>
      </div>

      <div class="card">
        <h3>Broker-Antwort lokal prüfen (untrusted input)</h3>
        <div class="row">
          <input id="reply-ref" placeholder="Fall-Referenz (optional, z.B. req-1a2b3c4d)" style="max-width:280px">
          <button class="btn secondary" onclick="classifyReply()">Antwort klassifizieren</button>
        </div>
        <textarea id="reply-text" rows="4" placeholder="Antworttext hier einfügen..."></textarea>
        <pre id="reply-result" style="display:none"></pre>
      </div>
    </section>

    <section id="tab-lab" class="tab">
      <div class="hero">
        <div>
          <h2>Privacy Research Lab</h2>
          <p>Lokale Simulation ohne Netzwerkzugriff (Naive Bayes, Mutual Information &amp; Verdünnungsmodell q).</p>
        </div>
        <button class="btn" onclick="runLab()">Simulation starten</button>
      </div>
      <div class="card">
        <pre id="lab-output">Klicke auf „Simulation starten“.</pre>
      </div>
    </section>
  </main>
</div>

<div id="toast" class="toast"></div>

<script>
const TOKEN = {json.dumps(token)};
async function api(path, body) {{
  const opts = body ? {{
    method: 'POST',
    headers: {{'Content-Type': 'application/json', 'X-Schroedinger-Token': TOKEN}},
    body: JSON.stringify(body)
  }} : {{
    headers: {{'X-Schroedinger-Token': TOKEN}}
  }};
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Fehler');
  return data;
}}
function toast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(() => el.style.display = 'none', 4200);
}}
function showTab(name, btn) {{
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (name === 'erasure') refreshCases();
}}
document.getElementById('dns-choice').addEventListener('change', (e) => {{
  document.getElementById('custom-dns-fields').style.display = e.target.value === 'custom' ? 'block' : 'none';
}});
async function refreshStatus() {{
  try {{
    const s = await api('/api/status');
    document.getElementById('home-status').textContent = JSON.stringify(s, null, 2);
  }} catch (e) {{
    document.getElementById('home-status').textContent = e.message;
  }}
}}
async function expressSetup() {{
  return startAutopilot();
}}
async function startAutopilot() {{
  try {{
    toast('Autopilot läuft...');
    const res = await api('/api/autopilot/run', {{
      name: document.getElementById('auto-name').value,
      email: document.getElementById('auto-email').value,
      password: document.getElementById('auto-pass').value,
      dns_choice: document.getElementById('auto-dns').value,
      launch_browser: document.getElementById('opt-browser').checked,
      auto_send: document.getElementById('opt-send').checked,
      auto_imap: document.getElementById('opt-imap').checked,
      background: document.getElementById('opt-daemon').checked
    }});
    document.getElementById('home-status').textContent = JSON.stringify(res, null, 2);
    toast('Autopilot abgeschlossen! Alle 4 Säulen aktiv.');
  }} catch (e) {{ toast(e.message); }}
}}
async function stopAutopilot() {{
  try {{
    const res = await api('/api/autopilot/stop', {{}});
    toast('Hintergrund-Autopilot gestoppt.');
    refreshStatus();
  }} catch (e) {{ toast(e.message); }}
}}
async function previewDns() {{
  try {{
    const choice = document.getElementById('dns-choice').value;
    const primary = document.getElementById('dns-primary').value;
    const res = await api('/api/dns/plan', {{choice, primary}});
    document.getElementById('dns-output').textContent = JSON.stringify(res, null, 2);
  }} catch (e) {{ toast(e.message); }}
}}
async function applyDns() {{
  try {{
    const choice = document.getElementById('dns-choice').value;
    const primary = document.getElementById('dns-primary').value;
    const res = await api('/api/dns/apply', {{choice, primary}});
    document.getElementById('dns-output').textContent = JSON.stringify(res, null, 2);
    toast(res.message || 'DNS-Aktion ausgeführt.');
  }} catch (e) {{ toast(e.message); }}
}}
async function loadPersonas() {{
  try {{
    const res = await api('/api/personas/sample');
    document.getElementById('persona-output').textContent = res.text;
  }} catch (e) {{ toast(e.message); }}
}}
async function launchIsolatedBrowser() {{
  try {{
    const res = await api('/api/browser/launch', {{name: 'schroedinger-isolated'}});
    toast('Isolierter Browser gestartet: ' + res.profile_dir);
  }} catch (e) {{ toast(e.message); }}
}}
async function saveProfileAndDraft() {{
  try {{
    const res = await api('/api/erasure/setup_and_draft', {{
      name: document.getElementById('prof-name').value,
      email: document.getElementById('prof-email').value,
      place: document.getElementById('prof-place').value
    }});
    toast('Profil gespeichert! ' + res.drafts_created + ' EU-Entwürfe erstellt.');
    refreshCases();
    refreshStatus();
  }} catch (e) {{ toast(e.message); }}
}}
async function createGdprCase() {{
  try {{
    const res = await api('/api/erasure/gdpr', {{
      action: document.getElementById('gdpr-action').value,
      recipient: document.getElementById('gdpr-recipient').value,
      email: document.getElementById('gdpr-email').value
    }});
    toast('DSGVO-Fall angelegt: ' + res.ref);
    refreshCases();
  }} catch (e) {{ toast(e.message); }}
}}
async function refreshCases() {{
  try {{
    const rows = await api('/api/erasure/cases');
    const body = document.getElementById('cases-body');
    body.innerHTML = '';
    for (const c of rows) {{
      const tr = document.createElement('tr');
      const cls = c.state === 'verified_erased' ? 'ok' : (c.overdue ? 'bad' : 'warn');
      tr.innerHTML = `
        <td><code>${{c.ref}}</code></td>
        <td>${{c.broker_name}}</td>
        <td>${{c.action}}</td>
        <td><span class="pill ${{cls}}">${{c.state_label}}</span></td>
        <td class="row">
          <button class="btn secondary" onclick="markSent('${{c.ref}}')">Versendet</button>
          <button class="btn secondary" onclick="verifyCase('${{c.ref}}')">Verifizieren</button>
        </td>`;
      body.appendChild(tr);
    }}
  }} catch (e) {{ toast(e.message); }}
}}
async function markSent(ref) {{
  try {{
    await api('/api/erasure/mark_sent', {{refs: [ref]}});
    toast('Als versendet markiert: ' + ref);
    refreshCases();
  }} catch (e) {{ toast(e.message); }}
}}
async function verifyCase(ref) {{
  try {{
    await api('/api/erasure/verify', {{ref}});
    toast('Unabhängig bestätigt: ' + ref);
    refreshCases();
  }} catch (e) {{ toast(e.message); }}
}}
async function createReminders() {{
  try {{
    const res = await api('/api/erasure/reminders', {{}});
    toast('Erinnerungs-Entwürfe: ' + (res.reminders || []).length);
    refreshCases();
  }} catch (e) {{ toast(e.message); }}
}}
async function classifyReply() {{
  try {{
    const res = await api('/api/erasure/classify', {{
      ref: document.getElementById('reply-ref').value,
      text: document.getElementById('reply-text').value
    }});
    const el = document.getElementById('reply-result');
    el.style.display = 'block';
    el.textContent = JSON.stringify(res, null, 2);
    refreshCases();
  }} catch (e) {{ toast(e.message); }}
}}
function downloadEvidence() {{
  window.location.href = '/api/erasure/evidence.zip?token=' + encodeURIComponent(TOKEN);
}}
async function runLab() {{
  try {{
    const res = await api('/api/lab/run', {{}});
    document.getElementById('lab-output').textContent = JSON.stringify(res, null, 2);
  }} catch (e) {{ toast(e.message); }}
}}
refreshStatus();
</script>
</body>
</html>
"""


def make_handler(token: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _authorized(self) -> bool:
            hdr = self.headers.get('X-Schroedinger-Token', '')
            qs = parse_qs(urlparse(self.path).query)
            qtok = qs.get('token', [''])[0]
            return secrets.compare_digest(hdr, token) or secrets.compare_digest(qtok, token)

        def _send_json(self, code: int, payload: object) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict:
            length = int(self.headers.get('Content-Length', '0') or '0')
            if length <= 0 or length > 1_048_576:
                return {}
            return json.loads(self.rfile.read(length).decode('utf-8'))

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == '/assets/who-are-you.png':
                img = ROOT / 'assets' / 'who-are-you.png'
                data = img.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if parsed.path == '/':
                if not self._authorized():
                    self.send_error(HTTPStatus.FORBIDDEN, 'Missing or invalid session token.')
                    return
                html = _app_html(token).encode('utf-8')
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return
            if not self._authorized():
                self._send_json(HTTPStatus.FORBIDDEN, {'error': 'Nicht autorisiert'})
                return
            try:
                if parsed.path == '/api/status':
                    self._send_json(200, center.get_status())
                elif parsed.path == '/api/personas/sample':
                    snap = active_snapshot(engine.DATA_ROOT / '.snapshots')
                    rows = engine.sample_local(engine.ROOT, engine.DATA_ROOT, 8, snapshot=snap)
                    text = '\n\n'.join(f"{r['persona']}\n{r['query']}" for r in rows)
                    self._send_json(200, {'text': text})
                elif parsed.path == '/api/erasure/cases':
                    self._send_json(200, center.list_cases())
                elif parsed.path == '/api/erasure/evidence.zip':
                    tmp_zip = center.data_rights_home() / 'evidence-export.zip'
                    center.export_evidence_zip(tmp_zip)
                    data = tmp_zip.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header('Content-Type', 'application/zip')
                    self.send_header('Content-Disposition', 'attachment; filename="schroedinger-evidence.zip"')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self._send_json(404, {'error': 'Not found'})
            except Exception as exc:
                self._send_json(400, {'error': str(exc)})

        def do_POST(self):
            if not self._authorized():
                self._send_json(HTTPStatus.FORBIDDEN, {'error': 'Nicht autorisiert'})
                return
            parsed = urlparse(self.path)
            try:
                body = self._read_json()
                if parsed.path == '/api/autopilot/run':
                    name = str(body.get('name', '')).strip()
                    email = str(body.get('email', '')).strip()
                    if name and email:
                        center.configure_profile(name=name, email=email, place='eu')
                    kwargs = dict(
                        dns_choice=body.get('dns_choice', 'adguard-public'),
                        launch_browser=bool(body.get('launch_browser', False)),
                        auto_send=bool(body.get('auto_send', False)),
                        auto_imap=bool(body.get('auto_imap', False)),
                        smtp_password=str(body.get('password', '')),
                    )
                    report = autopilot.AUTOPILOT.run_cycle(**kwargs)
                    bg = None
                    if body.get('background'):
                        bg = autopilot.AUTOPILOT.start_background(interval_seconds=3600, **{**kwargs, 'launch_browser': False})
                    self._send_json(200, {'report': report, 'background': bg})
                elif parsed.path == '/api/autopilot/stop':
                    self._send_json(200, autopilot.AUTOPILOT.stop_background())
                elif parsed.path == '/api/express':
                    cfg = center.load_wizard_config()
                    cfg.update({'completed': True, 'auto_drafts': True, 'deadline_monitoring': True})
                    center.save_wizard_config(cfg)
                    self._send_json(200, {'ok': True, 'wizard': cfg})
                elif parsed.path == '/api/dns/plan':
                    plat = detect_platform()['platform']
                    plan = dns_plan(plat, body.get('choice', 'keep'), 'dns', body.get('primary', ''))
                    self._send_json(200, plan)
                elif parsed.path == '/api/dns/apply':
                    plat = detect_platform()['platform']
                    plan = dns_plan(plat, body.get('choice', 'keep'), 'dns', body.get('primary', ''))
                    self._send_json(200, {'plan': plan, 'message': plan['adapter']})
                elif parsed.path == '/api/browser/launch':
                    info = center.launch_isolated_browser_profile(body.get('name', 'schroedinger'))
                    self._send_json(200, {'browser': info['browser'], 'pid': info['pid'], 'profile_dir': info['profile_dir']})
                elif parsed.path == '/api/erasure/setup_and_draft':
                    center.configure_profile(
                        name=body.get('name', ''),
                        email=body.get('email', ''),
                        place=body.get('place', 'eu'),
                    )
                    cfg = center.load_wizard_config()
                    cfg.update({'completed': True, 'erasure_opt_in': True, 'place': body.get('place', 'eu')})
                    center.save_wizard_config(cfg)
                    made = center.prepare_broker_drafts(limit=10)
                    self._send_json(200, {'drafts_created': len(made)})
                elif parsed.path == '/api/erasure/gdpr':
                    req = center.prepare_gdpr_case(body.get('action', 'auskunft'), body.get('recipient', ''), body.get('email', ''))
                    self._send_json(200, req)
                elif parsed.path == '/api/erasure/mark_sent':
                    self._send_json(200, {'marked': center.mark_case_sent(body.get('refs', []))})
                elif parsed.path == '/api/erasure/verify':
                    self._send_json(200, center.verify_case_erased(body.get('ref', '')))
                elif parsed.path == '/api/erasure/reminders':
                    self._send_json(200, center.create_reminder_drafts())
                elif parsed.path == '/api/erasure/classify':
                    self._send_json(200, center.classify_untrusted_reply(body.get('ref', ''), body.get('text', '')))
                elif parsed.path == '/api/lab/run':
                    self._send_json(200, privacy_lab.run(42, 1000))
                else:
                    self._send_json(404, {'error': 'Not found'})
            except Exception as exc:
                self._send_json(400, {'error': str(exc)})

    return Handler


def _open_app_window(url: str) -> None:
    try:
        from data_rights_core import browser as b
        _, path = b.find()
        profile = center.data_rights_home() / 'app_window_profile'
        profile.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            [path, f'--app={url}', f'--user-data-dir={profile}', '--no-first-run', '--no-default-browser-check'],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return
    except Exception:
        webbrowser.open(url)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description='SCHRÖDINGER ABSURDUM Modern Local App')
    parser.add_argument('--tk', action='store_true', help='Use classic Tkinter GUI instead of modern Web App')
    parser.add_argument('--no-browser', action='store_true', help='Start local server without launching browser')
    args = parser.parse_args(argv)
    if args.tk:
        from desktop import main as tk_main
        tk_main()
        return
    token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(token))
    port = server.server_address[1]
    url = f'http://127.0.0.1:{port}/?token={token}'
    print(f'SCHRÖDINGER ABSURDUM läuft lokal unter: {url}', flush=True)
    if not args.no_browser:
        threading.Timer(0.25, _open_app_window, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
