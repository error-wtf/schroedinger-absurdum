# Third-party components and notices

The project license applies to SCHRÖDINGER’s own code, artwork and released persona data as indicated by their manifests. It does not replace third-party terms.

- Desktop DEB and Python launcher archives use an existing Python/SQLite runtime and optionally Tk; they do not redistribute a desktop Python/Tk installer. Python: [PSF terms](https://docs.python.org/3/license.html); SQLite: [public-domain statement](https://sqlite.org/copyright.html).
- Optional encrypted DNS diagnostics install [dnspython](https://pypi.org/project/dnspython/) under the ISC license via the separate hash lock. BIND `dig` and [curl](https://curl.se/docs/copyright.html) are separately installed tools. The application does not install or redistribute AdGuard, Pi-hole or a VPN.
- The self-hosting recipe separately installs the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk/blob/main/LICENSE) (MIT) and its hash-locked dependencies. License and copyright notices in the dependency distributions remain applicable. The ZIP is source and a recipe, not a dependency-bundled container image.
- A Windows installer uses the [NSIS](https://nsis.sourceforge.io/License) installer stub and its selected compression implementation under their own terms. A separately built AppImage or Android APK requires an additional audit of the runtime components actually embedded in that binary; being listed in a build receipt is not a redistribution approval.
- Filter sources are described in [SHIELD_SOURCES.md](SHIELD_SOURCES.md). Optional downloads retain upstream names and terms; sources are not bundled automatically. See [ASSETS.md](ASSETS.md) for bundled image provenance.
