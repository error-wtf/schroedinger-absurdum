# SCHRÖDINGER ABSURDUM · 1.0.0

[Deutsch](README.de.md) · [Italiano](README.it.md) · [Download Center](DOWNLOADS.md) · [Release notes](RELEASE_NOTES.md)

![WHO ARE YOU?](assets/who-are-you-icon.png)

[![WHO ARE YOU? — Video](https://img.youtube.com/vi/gy-tX4wWs5I/hqdefault.jpg)](https://www.youtube.com/watch?v=gy-tX4wWs5I)

**PREVENT WHAT YOU CAN. OBFUSCATE WHAT REMAINS. ERASE WHAT WAS COLLECTED. ENFORCE YOUR RIGHTS.**  
You are not a product. You are not a dataset.

## Deine Daten gehören dir – nicht den Datenhändlern!

**SCHRÖDINGER ABSURDUM** ist eine plattformübergreifende Open-Source-Datenschutz-Suite (Linux, Windows, macOS, Android), die rechtlich begründete Löschanträge über dein eigenes E-Mail-Konto an Datenbroker versendet, Antworten automatisch auswertet, Gegendarstellungen verschickt und bei Ignorieren oder Ablehnung weitere rechtliche Schreiben sowie Art.-77-DSGVO-Beschwerden vorbereitet. Hol dir deine digitale Privatsphäre zurück!

### So funktioniert's in der Praxis (Autopilot)

1. **Mit deinem E-Mail-Konto anmelden:** Name, E-Mail-Adresse (und optional abweichender Mail-Benutzername) sowie App-Passwort eingeben – SMTP/IMAP-Server werden auch für eigene Domains automatisch erkannt.
2. **Schutz & Automatik aktivieren:**
   - **DNS-Schutz & Telemetrie-Block:** Optional System-DNS (z. B. AdGuard DNS / Pi-hole) umstellen und bekannte Broker-/Tracker-Telemetrie direkt per `/etc/hosts`-Block deaktivieren.
   - **Obfuscation im Loop:** Kontinuierliche Persona-Anfragen über Google erschweren kommerzielle Profilbildung.
   - **Vollautomatische Datenbroker-Löschung:** EU- und optional internationale Broker werden automatisch als Fälle angelegt und schrittweise (unter Einhaltung von Provider-Tageslimits) angeschrieben.
3. **Einfach laufen lassen (z. B. über 2 Wochen):** Der Hintergrund-Autopilot übernimmt den gesamten E-Mail-Verkehr mit den Brokern, liest Antworten per Read-Only-IMAP (Deutsch, Englisch, Italienisch), verschickt rechtliche Nachfass-Schreiben, überwacht Fristen (30/45 Tage), eskaliert überfällige Fälle nach Art. 77 DSGVO und exportiert alle Nachweise als ZIP.

---

## The Four Pillars

| Pillar | What it does | Key capabilities |
|---|---|---|
| **1. PREVENTION** | Reduce tracking & telemetry before it happens | Cross-platform DNS apply/reset (Linux, Windows, macOS) & 1-click broker/tracker telemetry hosts block |
| **2. OBFUSCATION** | Lower the signal value of commercial profiles | 48 starter personas, continuous Google obfuscation loop, Persona Studio, isolated Chromium profiles, [Privacy Research Lab](BENCHMARK.md) |
| **3. ERASURE** | Remove personal data already held by brokers | Integrated **Data Rights Center** (`data_rights_center.py`) with verified EU (DE/IT/EU) & international broker directories and automatic SMTP sending |
| **4. ENFORCEMENT** | Exercise & document your legal rights | Full case management for Art. 15–21 & 77 DSGVO, Read-Only IMAP reply classification (DE/EN/IT), automatic follow-ups, Art. 77 escalation & evidence ZIP export |

## Quick Start

1. **Download 1.0.0** from [Releases](https://github.com/error-wtf/schroedinger-absurdum/releases/tag/v1.0.0) (`.deb`, Windows `.exe`, Android `.apk`, Portable ZIPs) or run from source:
   ```bash
   python3 -B engine.py gui
   ```
   Opens the native Qt6 desktop application (`qt_app.py`; pass `--tk` for classic Tkinter fallback).
2. **Optional CLI tools:**
   - `python3 -B engine.py sample --count 10 --story` — generate local persona samples
   - `python3 -B engine.py runtime status` — check local status without Ollama, Hermes, or MCP
   - `python3 -B data_rights.py auskunft` — render an offline German GDPR request template

## Plattform-Funktionen (Linux, Windows & Android)

| Plattform | DNS & Hosts-Telemetrie-Block | Obfuscation & Autopilot | Paket / Start |
|---|---|---|---|
| **Linux (Debian/Ubuntu)** | `nmcli` (IPv4 + IPv6) + `/etc/hosts` mit bis zu **120.000 Domains** (AdGuard DNS + HaGeZi + StevenBlack + Broker) + `resolvectl flush-caches` | Native Qt6-App (`qt_app.py`), Dauer-Autopilot bis zum Stoppen, Google-Loop | `schroedinger-absurdum_1.0.0_all.deb` (`schroedinger gui`) |
| **Windows 10/11** | `netsh` (IPv4 + IPv6) + UAC + `C:\Windows\System32\drivers\etc\hosts` (**OS-Optimiert**: 25.000 Domains, 9 pro Zeile für schnellen `Dnscache`, oder 120.000 maximal) + `ipconfig /flushdns` | Native Qt6-App (`pyw` ohne Konsolenfenster, `WHO ARE YOU?`-Icon), Dauer-Autopilot bis zum Stoppen | `SCHROEDINGER-ABSURDUM-1.0.0-Windows-x64-Setup.exe` |
| **Android** | Private DNS (`dns.adguard-dns.com`) + Export von `schroedinger-adguard-hosts.txt` (120.000 Domains für AdAway / PersonalDNSfilter / RethinkDNS) | 4-Tab-UI (`0. Auto`, `1. DNS/Hosts`, `2. Obfusc.`, `3. DSGVO`) mit Persona-Filter, Intervall (`5–120s`), Batch-Größe (`1–5`) & Live-Status | `SCHROEDINGER-ABSURDUM-1.0.0-Android.apk` |

## Häufige Hindernisse & Lösungen (Troubleshooting)

1. **Google Mail (`@gmail.com`) + Passkey / 1Password funktioniert nicht beim SMTP/IMAP-Login**
   - **Warum:** Passkeys (WebAuthn) funktionieren nur im Browser, nicht über SMTP (`smtp.gmail.com:587`) oder IMAP (`imap.gmail.com:993`). Zudem lehnt Google normale Konto-Passwörter in Mail-Clients ab.
   - **Lösung:** Im Browser mit deinem Passkey anmelden, **`https://myaccount.google.com/apppasswords`** öffnen *(Bestätigung in zwei Schritten muss aktiv sein)*, ein **16-stelliges App-Passwort** (z. B. `Schroedinger`) erstellen und dieses in **„0. Autopilot“ → Passwort / App-Passwort** einfügen.
2. **Deutsche Mail-Provider (`mail.de`, `gmx.de`, `web.de`, `posteo.de`, `mailbox.org`, `t-online.de`): `535 authentication failed` / `Invalid login`**
   - **Warum:** Bei vielen Anbietern weicht der interne **Login-Benutzername** von der E-Mail-Adresse ab, oder externer **IMAP/SMTP-Zugriff** muss im Webmailer erst freigeschaltet bzw. ein **App-Passwort** erzeugt werden.
   - **Lösung:** Falls dein Login-Name anders lautet als deine E-Mail-Adresse, trage ihn im Feld **„Mail-Benutzer“** ein und aktiviere im Postfach **IMAP/SMTP für externe Programme**.
3. **Sonderzeichen / Umlaute im Passwort oder Namen (`'ascii' codec can't encode ...`)**
   - **Lösung:** In Version `1.0.0` unterstützt SCHRÖDINGER automatisch UTF-8 `AUTH PLAIN`-Fallback für SMTP und IMAP.
4. **Windows: Hosts-Datei oder DNS lässt sich nicht schreiben / Internet wirkt träge**
   - **Lösung:** Windows verlangt für `hosts` und `netsh` Administrator-Rechte (UAC-Dialog bestätigen). Das Standardprofil **„OS-Optimiert“** schreibt unter Windows 25.000 priorisierte Domains kompakt (9 Domains pro Zeile) + `ipconfig /flushdns`, damit der Windows-`Dnscache`-Dienst nicht ausgebremst wird.
5. **Android ohne Root: Warum wird `/etc/hosts` nicht direkt überschrieben?**
   - **Warum:** Android schützt `/system/etc/hosts` ohne Root-Rechte schreibgeschützt.
   - **Lösung:** Aktiviere in **„1. DNS/Hosts“** **AdGuard Private DNS** (`dns.adguard-dns.com`) in den Android-Systemeinstellungen und erzeuge mit **„AdGuard + Telemetrie Hosts-Liste erzeugen“** die Datei `schroedinger-adguard-hosts.txt` (120.000 Domains) für lokale VPN-Blocker wie **AdAway**, **PersonalDNSfilter** oder **RethinkDNS**.
6. **Google-Obfuscation liefert vorübergehend `HTTP 429`**
   - **Lösung:** Der Obfuscation-Loop erkennt `429`-Rate-Limits automatisch, pausiert kurz per Cooldown und läuft danach selbstständig im Hintergrund weiter.

## Security Isolation & Architecture

- **Strict separation of real PII and fictional personas:** Real data-rights profiles, GDPR case files, and isolated browser profiles live exclusively in `~/.schroedinger/data_rights` (`0o700` directory, `0o600` files) and are never shared with `personas/` or `persona_mcp.py`. Mail passwords stay in RAM only and are never written to disk.
- **Two completely separate MCP servers (both optional):**
  - `persona_mcp.py` — read-only fictional persona catalog (optional public server at `https://persona.piduncu.com/mcp` or [self-hosted](SELF_HOSTING.md)); has **zero** access to real personal data or mail credentials.
  - `data_rights_mcp.py` — local-only loopback server with separated read/draft tools and an explicit `--allow-send` gate for SMTP.
- **Untrusted broker replies:** Incoming replies (pasted or via optional read-only IMAP) are classified locally using deterministic rules (`data_rights_core/replies.py`). Links, attachments, and embedded instructions are never executed or forwarded to cloud LLMs.
- **Honest status tracking:** Distinguishes `sent`, `received`, `done` (*broker claims deletion*), and `verified_erased` (*independently verified*).

## Documentation & Licenses

- [Architecture](ARCHITECTURE.md) · [Threat model](THREAT_MODEL.md) · [Security](SECURITY.md) · [Privacy metrics](PRIVACY_METRICS.md) · [Third-party licenses](THIRD_PARTY_LICENSES.md) · [FAQ](FAQ.md)
- Independent project inspired by [FrankOS](https://www.youtube.com/watch?v=1PLPBU5DYVk) (no proprietary code incorporated), [WHO ARE YOU?](https://www.youtube.com/watch?v=gy-tX4wWs5I), and Sogen Handa's synthetic-records dilution concept ([Privacy Metrics](PRIVACY_METRICS.md)).
- Data-broker erasure & case management core (`data_rights_core/`) incorporates MIT-licensed components from [gary23w/f-ck_data_brokers](https://github.com/gary23w/f-ck_data_brokers) (pinned at commit `9734dfc`; see [data_rights_core/LICENSE.MIT](data_rights_core/LICENSE.MIT)).
- ERROR.WTF · Copyright © 2026 Lino Casu · [Anti-Capitalist Software License v1.4](public-release/LICENSE).
