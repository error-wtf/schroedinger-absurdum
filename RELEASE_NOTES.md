# Notes for 1.0.0

SCHRÖDINGER ABSURDUM 1.0.0 unifies all four privacy pillars — **Prevention**, **Obfuscation**, **Erasure**, and **Enforcement** — into a single cross-platform application (Linux, Windows, macOS, and Android) with a native Qt6 desktop interface (`qt_app.py`), an updated native Android APK (`MainActivity.java`), and a 1-Click Autopilot (`autopilot.py`).

- **Prevention**: Real OS-level DNS configuration and broker/telemetry hosts blocking (`system_apply.py`) across Linux (`nmcli`/`resolvectl`/`/etc/hosts`), Windows (`netsh`/PowerShell/`hosts` with UAC elevation), and macOS (`networksetup`/`/etc/hosts`), plus Android Private DNS setup.
- **Obfuscation**: 48 starter personas plus real background Google Suggest / Google News obfuscation loop (`real_obfuscation.py`) with HTTP 429 cooldown handling.
- **Erasure & Enforcement**: Vendored `gary23w/f-ck_data_brokers` core (`data_rights_core/`, MIT License) with EU/DE/IT/international broker directory (`data_rights_center.py`), automated SMTP submission (including DE/EU providers, DNS MX auto-detection, UTF-8 `AUTH PLAIN` fallback, and auto-reconnect), IMAP reply classification, deadline reminders, escalations, and evidence ZIP export.
- **Security Isolation**: Real user/GDPR data (`~/.schroedinger/data_rights`, `0o700`/`0o600`) is strictly separated from fictional personas, and the loopback-only local Data Rights MCP (`data_rights_mcp.py`) requires explicit `--allow-send` authorization for sending.

## Upgrade and availability

Back up your existing profile before an update. Do not remove your old data directory; the application and Persona catalog have independent versions. For the actual downloads and limitations use the [Download Center](DOWNLOADS.md) and the release manifest.

## 0.9.0-rc.3

This prerelease adds individually approved cleartext DNS, DoT and DoH diagnostics for a selected resolver. Encryption verifies the configured peer name and certificate; no secondary resolver, redirect, proxy or system change is implied. Keep current DNS is still the default. AdGuard Public and Family are separate optional third-party choices; local Pi-hole and other custom resolvers remain selectable. See [DNS diagnostics](DNS_DIAGNOSTICS.md) for the optional tools and Android preview limits.

The local data-rights assistant adds drafts for GDPR Articles 18, 19 and 77. These are templates, not a case manager or a sending service. The build pipeline now preserves Unix executable permissions when collecting artifacts. Local candidates and simulated profiling metrics still do not establish an effect on a real profile.

## 0.9.0-rc.2 and independent Persona editions

This prerelease separates persona data editions from application packages. The Persona Snapshot Manager includes optional ERROR.WTF and self-hosted/community libraries, previews, explicit downloads, offline integrity verification, install/activate, layered libraries and rollback. Own personas are stored separately and take precedence over a corpus. No official connection is needed to start or use the app.

The only official MCP is https://persona.piduncu.com/mcp. First data editions: 1.0.0 starter and 1.1.0 complete. The service is read-only and uses signed, data-only snapshot releases. The SDK and dependencies are pinned for the self-hosted server. See [Download Center](DOWNLOADS.md), [MCP API](MCP_API.md) and [Snapshot format](SNAPSHOT_FORMAT.md).

Upgrade after backing up your user profile. Where the application profile is unchanged, local Persona Studio data and existing sources are retained. Run an explicit integrity check before activating a downloaded edition. Platform availability, test scope, omissions, direct software downloads and per-file hashes are recorded on the actual release and in `RELEASE_MANIFEST.json`; this document does not promise a build for every platform. Licensing: [Anti-Capitalist Software License v1.4](public-release/LICENSE).
