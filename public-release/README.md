# SCHRÖDINGER ABSURDUM — WHO ARE YOU?

![WHO ARE YOU?](../assets/who-are-you.png)

**Be the person you want to be.**

A source-available privacy experiment by [error.wtf](https://error.wtf/). Explore synthetic fictional personas and the limitations of commercial profiling. In the age of AI, everyone can create their own characters, stories and identities. You are invited to modify, remix and invent your own personas rather than accept a profile assigned to you by an algorithm.

## Humanist values

The fictional personas oppose manipulative behaviour, gaslighting, abuse of power, coercion and consumer pressure. They value empathy, autonomy, solidarity and critical self-reflection. This is about behaviour, not stigmatizing medical diagnoses.

## Choose your edition

- **Python Snapshot:** no AI, account, GPU or supervisor required. Includes a curated persona corpus and a local query generator.
- **Local AI edition (planned):** optional local model for extending the corpus. No cloud fallback.

New curated snapshots can be published independently of the app. The optional official Persona MCP is https://persona.piduncu.com/mcp. See the [Download Center](../DOWNLOADS.md) and [Snapshot Manager](../SNAPSHOT_FORMAT.md). Your own personas, snapshots, DNS providers, models and MCP servers remain supported; no mandatory cloud or app telemetry. The software does not promise to change advertising or recommendation feeds.

## Privacy Shield (development)

Prevention comes first, and Persona Obfuscation complements it. The four layers
are prevention, optional local discovery, obfuscation research and data rights.
Keep your current DNS by default; custom resolvers and skipping setup remain
available on Linux, Windows, macOS and Android. AdGuard is an optional choice,
not a dependency. Preparation never changes DNS, installs a VPN or uses a hidden
public fallback. Personas, local AI and own data sources remain independent.
See [tested scope and limitations](../ARCHITECTURE.md) and [list sources](../SHIELD_SOURCES.md).
The rule and persona libraries are separate; an official read-only provider is
optional and does not receive DNS histories, private queries or persona state.

## Quick start

The snapshot runs as a Python command-line tool on Linux, Windows, macOS
and Android via Termux. See the [installation guide](../README.md#schnellstart)
for commands and privacy settings. The `sample` and `loop` commands print ideas
locally. Press Ctrl-C to stop the loop. The `open` command previews a curated
absurd DIY phrase and sends it to your chosen search engine only after confirmation.

## Inspiration

[WHO ARE YOU? — video selected by the author](https://www.youtube.com/watch?v=gy-tX4wWs5I)

[FrankOS inspiration](https://www.youtube.com/watch?v=1PLPBU5DYVk)

## License

Copyright © 2026 Lino Casu. License: [Anti-Capitalist Software License v1.4](https://anticapitalist.software/). Source-available, not OSI open source. The license text is included in LICENSE. Third-party assets require independent permission; verify image rights before publication. Do not imply ownership of third-party fictional characters.

## Platform support
Python snapshot targets Linux, Windows, macOS and Android via Termux. Android background operation is limited. Native artifacts, actual tests and prerequisites are recorded per platform in the release manifest. ZIP launchers and the NSIS installer do not bundle Python or Tk. A development APK is not a production-signed release. See [Deutsch](../README.md) or [English](../README.en.md).
