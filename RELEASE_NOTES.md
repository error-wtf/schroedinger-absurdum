# Notes for 0.9.0-rc.2

This prerelease separates persona data editions from application packages. The Persona Snapshot Manager includes optional ERROR.WTF and self-hosted/community libraries, previews, explicit downloads, offline integrity verification, install/activate, layered libraries and rollback. Own personas are stored separately and take precedence over a corpus. No official connection is needed to start or use the app.

The only official MCP is https://persona.piduncu.com/mcp. First data editions: 1.0.0 starter and 1.1.0 complete. The service is read-only and uses signed, data-only snapshot releases. The SDK and dependencies are pinned for the self-hosted server. See [Download Center](DOWNLOADS.md), [MCP API](MCP_API.md) and [Snapshot format](SNAPSHOT_FORMAT.md).

Upgrade after backing up your user profile. Where the application profile is unchanged, local Persona Studio data and existing sources are retained. Run an explicit integrity check before activating a downloaded edition. Platform availability, test scope, omissions, direct software downloads and per-file hashes are recorded on the actual release and in `RELEASE_MANIFEST.json`; this document does not promise a build for every platform. Licensing: [Anti-Capitalist Software License v1.4](public-release/LICENSE).
