# Private Release-Kandidaten und spätere Distribution

Der RC baut aus einem sauberen Git-Checkout. `packaging/build.py` verwendet
für Python, Windows-Portable, Linux-DEB, Termux-DEB, Windows-Setup,
AppImage und das macOS-App/DMG dieselbe explizite Datei-Allowlist. Der
APK-Build hat eine separate, auf denselben Korpus beschränkte Gradle-Liste.
CI läuft nur im privaten Repository und erzeugt keine öffentlichen Releases.
Runner scannen die tatsächlich erzeugten Formate vor dem Artefakt-Transfer;
die lokale Prüfung prüft zusätzlich Git-HEAD-Historie und rekursiv entpackte
Pakete mit mehreren Offline-Scannern. `--structural-only` allein ist kein
freigebender lokaler Mehrscanner-Bericht.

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
Der vorgesehene offizielle Lesepunkt ist
[schroedinger.piduncu.com/mcp](https://schroedinger.piduncu.com/mcp).
