# 1.0.0 — Unified 4-Pillar Privacy Suite & Autopilot

- Unified 4-pillar architecture: Prevention (DNS/telemetry blocking), Obfuscation (48 personas + real Google Suggest/News loop with 429 cooldown), Erasure (real GDPR requests via SMTP + EU/DE/IT/international broker directory), and Enforcement (IMAP reply classification, automated reminders, escalations, and evidence ZIP export).
- 1-Click Autopilot & 2-week background loop (`autopilot.py`) handling SMTP submission, IMAP reply tracking, deadline reminders, and escalations automatically across Linux, Windows, macOS, and Android.
- Native Qt6 desktop GUI (`qt_app.py`) as primary interface alongside updated Android APK (`MainActivity.java`, `mobile.py`) with 1-Click Autopilot and Google Obfuscation Loop.
- Strict security isolation between real user/GDPR data (`~/.schroedinger/data_rights`, `0o700`/`0o600`) and fictional personas, plus loopback-only local Data Rights MCP (`data_rights_mcp.py`) with `--allow-send` gate.
- Vendored `gary23w/f-ck_data_brokers` core (`data_rights_core/`, MIT License) with DE/EU SMTP providers, DNS MX auto-detection, UTF-8 `AUTH PLAIN` fallback, and `SMTPServerDisconnected` auto-reconnect.
- Updated `WHO ARE YOU?` icon assets across desktop, Windows `.ico`, and Android, plus updated documentation and video preview.

# 0.9.0-rc.3 — Consent-based DNS diagnostics

- Separat erlaubter Resolver-Einzeltest für DNS, DoT und DoH, ohne Systemänderung, Redirect, Proxy oder Resolver-Fallback.
- Optionaler Family-Entwurf zusätzlich zu öffentlichem AdGuard DNS, eigenen Resolvern und unveränderter bestehender Konfiguration.
- Art. 18, 19 und 77 DSGVO als zusätzliche offline erzeugte Entwürfe. Kein automatischer Versand.
- Der Artefaktsammler erhält Ausführungsrechte von direkt ausführbaren Ausgaben.
- Persona-Dateneditionen bleiben unabhängig und werden durch das Software-Update nicht ersetzt.

# 0.9.0-rc.2 — Persona Snapshot Manager

- Optionaler offizieller Lesepunkt: https://persona.piduncu.com/mcp.
- Signierte Dateneditionen 1.0.0 (Starter) und 1.1.0 (vollständig), unabhängig vom Client-Release.
- Snapshot Manager mit Vorschau, Download, Verify, atomarer Installation, Layern, Offline und Rollback.
- Self-Hosting mit Hash-Lock, aktualisiertem MCP-SDK und neutraler Proxy-Vorlage.

# v0.8 – Decentralized Privacy Network

- Gemeinsamer Python-Kern, Desktop-Oberfläche, Termux-Starter und Android-Vorschau.
- Lokaler Benchmark mit Datensparsamkeitsarm und mehreren simulierten Angreifern.
- Separate Bibliothek mit Read-only-MCP, stdio und Streamable HTTP.
- Eigene Personas, Quellenliste, signierte Daten-Manifeste und atomare Aktivierung.
- Öffentliche Staging-Allowlist, Clean-Room-Git und lokale Secret-Scanner.
- Freiwillige Gemma-Entwürfe und lokaler DSGVO-Assistent.
