# SCHRÖDINGER ABSURDUM · 0.9.0-rc.3

[Deutsch](README.de.md) · [Italiano](README.it.md) · [Download Center](DOWNLOADS.md) · [Release notes](RELEASE_NOTES.md)

![WHO ARE YOU?](assets/who-are-you.png)

[![WHO ARE YOU? — Video](https://img.youtube.com/vi/gy-tX4wWs5I/hqdefault.jpg)](https://www.youtube.com/watch?v=gy-tX4wWs5I)

**PREVENT WHAT YOU CAN. OBFUSCATE WHAT REMAINS. ERASE WHAT WAS COLLECTED. ENFORCE YOUR RIGHTS.**  
You are not a product. You are not a dataset.

SCHRÖDINGER ABSURDUM is an offline-first, unified privacy application combining four pillars in one guided desktop and mobile experience — with no mandatory cloud service, telemetry, or email configuration:

1. **PREVENTION** — Preview and plan DNS filtering (custom resolver, Pi-hole, optional AdGuard DNS / Family mode, or local filter guides) without unsolicited system changes.
2. **OBFUSCATION** — 48 bundled fictional starter personas (`personas/`), Persona Studio, Snapshot Manager, isolated Chromium/Chrome/Edge/Brave browser profiles (`--remote-debugging-pipe`), and the [Privacy Research Lab](BENCHMARK.md) (including Mutual Information $I(X;Y)$ and synthetic dilution $q$).
3. **ERASURE** — Integrated **Data Rights Center** (`data_rights_center.py`, `data_rights_core/`) with verified European (DE/IT/EU) and international data broker directories, explicit GDPR applicability checks (no blind assumption that US-only brokers fall under GDPR), and automated local draft generation.
4. **ENFORCEMENT** — Full local case management for all 7 GDPR rights (Art. 15, 16, 17, 18, 19, 21, 77 DSGVO), deadline tracking (30/45 days), deterministic offline reply classification, honest status separation (*claimed erased* vs. *independently verified*), and verifiable evidence ZIP export.

## Start here (Guided App & CLI)

1. Choose a package in the [Download Center](DOWNLOADS.md) or run directly from source:
   ```bash
   python3 -B engine.py gui
   ```
   The **First-Run Wizard** (`wizard_ui.py`) guides you step by step through DNS Prevention and the voluntary Erasure opt-in. Every step can be skipped or changed at any time.
2. CLI quick checks:
   - `python3 -B engine.py sample --count 10 --story` — generate local persona samples
   - `python3 -B engine.py runtime status` — check local status without Ollama, Hermes, or MCP
   - `python3 -B data_rights.py auskunft` — render an offline German GDPR template
3. **Optional MCP servers (strictly isolated):**
   - **Persona MCP** (`persona_mcp.py`, read-only fictional personas; optional public catalog at `https://persona.piduncu.com/mcp` or [self-hosted](SELF_HOSTING.md)) — has **zero** access to real personal data, mail credentials, or GDPR case files.
   - **Local Data Rights MCP** (`data_rights_mcp.py`) — runs locally on loopback only, separates read/draft tools from sending tools (`--allow-send` required), and never forwards untrusted broker replies to external LLMs.

![Persona Snapshot Manager from the desktop app](assets/persona-snapshot-manager.png)

## Security Isolation & What the Evidence Means

- **Strict separation of real PII and fictional personas:** Real data-rights profiles, case logs, and isolated browser profiles live exclusively in `~/.schroedinger/data_rights` (`0o700` directory, `0o600` files) and are never shared with `persona_mcp.py`.
- **Untrusted broker replies:** Incoming replies (pasted or via optional read-only IMAP) are classified locally with deterministic rules (`data_rights_core/replies.py`). Links, attachments, and instructions inside replies are never executed automatically.
- **No unapproved sending:** Drafts are always created locally first. Sending via SMTP or opening web forms requires explicit user action; identity documents are never requested or uploaded.
- **DNS & Research Lab limits:** DNS filtering cannot block server-side collection or direct IP connections. The [research lab](BENCHMARK.md) evaluates synthetic models (`PRIVACY_METRICS.md`) and does not guarantee real-world anonymity.

[Architecture](ARCHITECTURE.md) · [Threat model](THREAT_MODEL.md) · [Security](SECURITY.md) · [Third-party licenses](THIRD_PARTY_LICENSES.md) · [FAQ](FAQ.md) · [Contributing](CONTRIBUTING.md) · [Support](SUPPORT.md)

Independent project. Inspiration: [FrankOS](https://www.youtube.com/watch?v=1PLPBU5DYVk) (no proprietary code incorporated), [WHO ARE YOU?](https://www.youtube.com/watch?v=gy-tX4wWs5I), and Sogen Handa's synthetic-records dilution concept (`PRIVACY_METRICS.md`). Incorporates MIT-licensed data-broker erasure components from [gary23w/f-ck_data_brokers](https://github.com/gary23w/f-ck_data_brokers) (commit `9734dfc`; see [data_rights_core/LICENSE.MIT](data_rights_core/LICENSE.MIT)). See [image provenance](ASSETS.md).

ERROR.WTF · Copyright © 2026 Lino Casu · [Anti-Capitalist Software License v1.4](public-release/LICENSE). Source-available anti-capitalist software; not an OSI-approved license.

Verified RC.3 base downloads (prerelease): [Linux DEB](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/schroedinger-absurdum_0.9.0-rc.3_all.deb) · [Linux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Linux-x64-Portable.zip) · [Windows Setup](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Setup.exe) · [Windows ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Portable.zip) · [Termux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Android-Termux.zip) · [macOS ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-macOS-Portable.zip) · [Full Offline ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Full-Offline.zip) · [Self-Hosting ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-MCP-SelfHosting.zip) · [Source ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Source.zip).

[Real RC.3 screenshots](SCREENSHOTS.md).
