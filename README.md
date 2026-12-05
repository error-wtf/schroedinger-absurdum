# SCHRÖDINGER ABSURDUM · 0.9.0-rc.3

[Deutsch](README.de.md) · [Italiano](README.it.md) · [Download Center](DOWNLOADS.md) · [Release notes](RELEASE_NOTES.md)

![WHO ARE YOU?](assets/who-are-you.png)

Prevent what you can. Protect what remains. You are not a dataset.

SCHRÖDINGER is an offline-first privacy tool with a fictional Persona Studio, a local Data Broker Obfuscation engine, optional tracking-prevention integrations, a privacy research lab and a separate data-rights assistant. It offers 48 fictional personas with stories and search fragments. No registration, telemetry, mandatory DNS provider, AI model or cloud service.

## Start here

1. Choose an available package in the [Download Center](DOWNLOADS.md). Read the [platform prerequisites](PLATFORMS.md); portable launchers use your existing Python and Tk, and do not claim to be native binaries.
2. From the extracted Python distribution, run `python3 -B engine.py sample --count 10 --story` or start the GUI with `python3 -B engine.py gui`. `python3 -B engine.py runtime status` works without Ollama, Hermes or MCP.
3. Keep your DNS as-is or open Privacy Center to preview a custom resolver (including Pi-hole), public AdGuard DNS, the separately optional Family mode, or instructions for an optional local filter. The [DNS diagnostic](DNS_DIAGNOSTICS.md) contacts only a confirmed numeric address; it does not change settings, install a resolver or fall back. DoT and DoH verify the configured peer; their tools are optional. The Android app can preview and open system settings for a compatible Private DNS hostname; it does not set the hostname or provide a VPN.
4. Open Persona Studio to edit your own figures. The [Persona Snapshot Manager](SNAPSHOT_FORMAT.md) previews, imports, selects and rolls back compatible sets without reinstalling the app. It can start completely offline. The optional official read-only catalog is https://persona.piduncu.com/mcp. Keep it disabled or [self-host](SELF_HOSTING.md) and choose your own source. Persona data editions are independent of software packages.

![Persona Snapshot Manager from the desktop app](assets/persona-snapshot-manager.png)

## What the evidence means

The scheduler combines local candidates; a candidate is not a request. Manual browser handoff requires separate approval. The optional [local model worker](MAINTENANCE.md) drafts reviewable text, never an automatic publication. The emergency stop applies to new actions in the selected client profile and cannot recall already emitted requests or replace an OS firewall. An independent catalog server has its own lifecycle.

DNS filtering can suppress requests for known tracker domains, but cannot distinguish every tracker, first-party purpose, server-side collection or direct IP access. Third-party resolvers see the queries sent to them; AdGuard is not a partner or prerequisite. Public AdGuard DNS does not use this app’s private filter lists.

The [research lab](BENCHMARK.md) compares minimization and synthetic insertion under specified models. Its results are not evidence of protection, erasure, anonymity or misclassification of a real profile. Unusual synthetic patterns may be identifying. The separate [data-rights assistant](DATA_RIGHTS.md) prepares local GDPR drafts for Articles 15, 16, 17, 18, 19, 21 and 77. It neither keeps case files nor sends requests.

[Architecture](ARCHITECTURE.md) · [Threat model](THREAT_MODEL.md) · [Security](SECURITY.md) · [FAQ](FAQ.md) · [Contributing](CONTRIBUTING.md) · [Support](SUPPORT.md)

Independent project. Inspiration: [FrankOS](https://www.youtube.com/watch?v=1PLPBU5DYVk) (no proprietary code incorporated), [WHO ARE YOU?](https://www.youtube.com/watch?v=gy-tX4wWs5I). See [image provenance](ASSETS.md).

ERROR.WTF · Copyright © 2026 Lino Casu · [Anti-Capitalist Software License v1.4](public-release/LICENSE). Source-available anti-capitalist software; not an OSI-approved license.

Verified downloads (prerelease): [Linux DEB](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/schroedinger-absurdum_0.9.0-rc.3_all.deb) · [Linux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Linux-x64-Portable.zip) · [Windows Setup](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Setup.exe) · [Windows ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Portable.zip) · [Termux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Android-Termux.zip) · [macOS ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-macOS-Portable.zip) · [Full Offline ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Full-Offline.zip) · [Self-Hosting ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-MCP-SelfHosting.zip) · [Source ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Source.zip).

[Real RC.3 screenshots](SCREENSHOTS.md).
