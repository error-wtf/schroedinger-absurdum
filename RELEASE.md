# Release-Kandidaten und Distribution

Die Pakete entstehen aus einer eingefrorenen Quellrevision. `packaging/build.py` verwendet
für Python, Windows-Portable, Linux-DEB, Termux-DEB, Windows-Setup,
AppImage und das macOS-App/DMG dieselbe explizite Datei-Allowlist. Der
APK-Build hat eine separate, auf denselben Korpus beschränkte Gradle-Liste.
CI führt Quell- und Plattformprüfungen durch; sie veröffentlicht keine Releases.
Die Freigabeprüfung erfasst tatsächlich erzeugte Formate, die Git-Historie
und rekursiv entpackte Pakete mit mehreren Offline-Scannern. `--structural-only`
allein ist kein freigebender lokaler Mehrscanner-Bericht.

1. Erzeuge eine frische Staging-Struktur mit `python packaging/build.py clean PRUEFORDNER`.
   Der Builder verwendet eine Datei-Allowlist und einen neuen initialen
   Commit ohne Remote. Er übernimmt weder die private Git-Historie noch
   Zugangsdaten, Modellkonfigurationen, Datenbanken oder interne Prompts.
2. Baue Artefakte und führe Plattform- und Sicherheitstests durch.
   `packaging/release_audit.py` untersucht Staging, Archive und unterstützte
   Installer lokal. Die Scanner geben nur Status und maskierte Fundstellen
   aus. Gitleaks, TruffleHog und Trivy müssen verfügbar sein. Prüfe ein
   Container-Image zusätzlich lokal mit dem Trivy-Secret-Scanner.
3. Signiere den Daten-Snapshot mit einem separat verwalteten Ed25519-Schlüssel.
   Verteile den vertrauenswürdigen öffentlichen Schlüssel unabhängig vom ZIP.
   Der APK-Debug-Schlüssel und die Installer des Prüfpakets gelten nicht
   als Veröffentlichungsnachweis.
4. Eine Veröffentlichung erfolgt erst nach bestandenen Prüfungen,
   unabhängig überprüften Asset-Rechten und ausdrücklicher Freigabe.
   GitHub Actions erzeugt Prüfartefakte und hat keine Schreibrechte für
   eine Veröffentlichung.

Der öffentliche Container benötigt keinen Zugriff auf interne Dienste.
Der optionale offizielle Lesepunkt ist https://persona.piduncu.com/mcp.
Softwarepakete und Datenversionen sind unabhängig. Siehe [Release Notes](RELEASE_NOTES.md).
