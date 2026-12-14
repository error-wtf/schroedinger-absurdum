# SCHRÖDINGER ABSURDUM · 0.9.0-rc.3

[Deutsch](README.de.md) · [Italiano](README.it.md) · [Download Center](DOWNLOADS.md) · [Release notes](RELEASE_NOTES.md)

![WHO ARE YOU?](assets/who-are-you-icon.png)

[![WHO ARE YOU? — Video](https://img.youtube.com/vi/gy-tX4wWs5I/hqdefault.jpg)](https://www.youtube.com/watch?v=gy-tX4wWs5I)

**PREVENT WHAT YOU CAN. OBFUSCATE WHAT REMAINS. ERASE WHAT WAS COLLECTED. ENFORCE YOUR RIGHTS.**  
You are not a product. You are not a dataset.

**SCHRÖDINGER ABSURDUM** is an offline-first, unified privacy application with a modern local app interface (`ui_web.py`) and native Android companion app — with zero mandatory cloud services, telemetry, or account registration.

## The Four Pillars

| Pillar | What it does | Key capabilities |
|---|---|---|
| **1. PREVENTION** | Reduce tracking & telemetry before it happens | DNS setup & preview (own resolver, Pi-hole, optional AdGuard DNS / Family mode, local filter guides) — never changes system DNS without consent |
| **2. OBFUSCATION** | Lower the signal value of commercial profiles | 48 starter personas, Persona Studio, Snapshot Manager, isolated Chromium/Chrome/Edge/Brave profiles (`--remote-debugging-pipe`), and the [Privacy Research Lab](BENCHMARK.md) |
| **3. ERASURE** | Remove personal data already held by brokers | Integrated **Data Rights Center** (`data_rights_center.py`) with verified EU (DE/IT/EU) & international broker directories, strict GDPR applicability tags, and 1-click local draft generation |
| **4. ENFORCEMENT** | Exercise & document your legal rights | Full case management for all 7 GDPR rights (Art. 15, 16, 17, 18, 19, 21, 77 DSGVO), 30/45-day deadline tracking, deterministic reply classification, and verifiable evidence ZIP export |

## Quick Start

1. **Install or run from source** ([Download Center](DOWNLOADS.md) · [Platform Prerequisites](PLATFORMS.md)):
   ```bash
   python3 -B engine.py gui
   ```
   Opens the modern local app on `127.0.0.1` (token-protected, frameless `--app` browser window; pass `--tk` for classic Tkinter).
2. **Use Express Setup** on the start screen to configure your preferences in one click, launch an isolated browser without your everyday cookies, or create your first EU data-broker deletion drafts.
3. **Optional CLI tools:**
   - `python3 -B engine.py sample --count 10 --story` — generate local persona samples
   - `python3 -B engine.py runtime status` — check local status without Ollama, Hermes, or MCP
   - `python3 -B data_rights.py auskunft` — render an offline German GDPR request template

## Security Isolation & Architecture

- **Strict separation of real PII and fictional personas:** Real data-rights profiles, GDPR case files, and isolated browser profiles live exclusively in `~/.schroedinger/data_rights` (`0o700` directory, `0o600` files) and are never shared with `personas/` or `persona_mcp.py`.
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
