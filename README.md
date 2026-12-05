# SCHRÖDINGER ABSURDUM v0.8

![WHO ARE YOU?](assets/who-are-you.png)

**Be the person you want to be.** SCHRÖDINGER ist eine lokale Bibliothek für
fiktive Personas und ein Forschungswerkzeug für Datenschutz. Der Snapshot
enthält 48 Personas und benötigt weder ein Konto noch ein KI-Modell.

[![Be who you want! – Video auf YouTube ansehen](https://i.ytimg.com/vi/gy-tX4wWs5I/hqdefault.jpg)](https://www.youtube.com/watch?v=gy-tX4wWs5I)

- [Plattformen und Installation](PLATFORMS.md)
- [Privacy Lab und Benchmark](BENCHMARK.md)
- [Eigene Personas und verteilte Quellen](FEDERATION.md)
- [Self-Hosting und MCP](SELF_HOSTING.md)
- [Sicherheit](SECURITY.md) und [DSGVO-Assistent](DATA_RIGHTS.md)

```sh
python3 -X utf8 engine.py sample --count 10 --story
python3 -X utf8 engine.py gui
python3 -X utf8 privacy_lab.py --output privacy_lab_report.json
```

Der Browsermodus ist standardmäßig abgeschaltet. Für eine einzelne, vorab
angezeigte Suche aus dem gemeinsamen Themenkorpus braucht es
`engine.py open --allow-external` und eine zusätzliche Bestätigung.
Der lokale Betrieb erfasst keine Telemetrie.

SCHRÖDINGER garantiert nicht, dass Suchmaschinen, Werbenetzwerke oder
Datenbroker ein Nutzerprofil löschen, ignorieren oder falsch klassifizieren.
Die Wirkung wird lokal und – sofern ausdrücklich aktiviert – in kontrollierten
Experimenten gemessen.

Herausgeber der offiziellen Persona-Snapshots ist ERROR.WTF.
Copyright © 2026 Lino Casu. [Anti-Capitalist Software License v1.4](public-release/LICENSE).
