# SCHRÖDINGER ABSURDUM v0.8

[English](public-release/README.md) · [Lizenz](public-release/LICENSE)

![WHO ARE YOU?](assets/who-are-you.png)

**Be the person you want to be.** SCHRÖDINGER ist eine lokale Bibliothek für
fiktive Personas und ein Forschungswerkzeug für Datenschutz. Der Snapshot
enthält 48 Personas und benötigt weder ein Konto noch ein KI-Modell.
Dieses Repository stellt den Quellcode bereit, keine freigegebenen Installer.

## Schnellstart

Im Quellordner mit Python 3 und SQLite ausführen. Die GUI braucht zusätzlich Tk.

```sh
python3 -X utf8 engine.py sample --count 10 --story
python3 -X utf8 engine.py gui
python3 -X utf8 privacy_lab.py
```

- [Plattformen und Installation](PLATFORMS.md)
- [Privacy Lab und Benchmark](BENCHMARK.md)
- [Eigene Personas und verteilte Quellen](FEDERATION.md)
- [Self-Hosting und MCP](SELF_HOSTING.md)
- [Sicherheit](SECURITY.md) und [DSGVO-Assistent](DATA_RIGHTS.md)
- [Quellstand und Paketfreigabe](RELEASE.md)

## Was lokal bleibt

Suchideen werden lokal erzeugt. Eine einzelne Browserübergabe erfordert
`engine.py open --allow-external` und eine ausdrückliche Bestätigung der
angezeigten Phrase. Der lokale Betrieb erfasst keine Telemetrie.
Privacy Lab und Benchmark arbeiten mit simulierten Daten. Sie belegen weder
Anonymität noch Änderungen an echten Profilen von Werbenetzwerken,
Suchmaschinen oder Datenbrokern.

## Videos und Inspiration

Die Vorschaubilder stammen von YouTube. Ein Klick öffnet das zugehörige Video.

[![Be who you want! – Video auf YouTube ansehen](https://i.ytimg.com/vi/gy-tX4wWs5I/hqdefault.jpg)](https://www.youtube.com/watch?v=gy-tX4wWs5I)

[![FrankOS – Video auf YouTube ansehen](https://i.ytimg.com/vi/1PLPBU5DYVk/hqdefault.jpg)](https://www.youtube.com/watch?v=1PLPBU5DYVk)

Herausgeber der offiziellen Persona-Snapshots ist ERROR.WTF.
Copyright © 2026 Lino Casu. [Anti-Capitalist Software License v1.4](public-release/LICENSE).
