# Plattformen

Der universelle Python-Snapshot verwendet Python ab 3.9 und SQLite.
Für den optionalen Modellbenchmark installiere die separat versionierten
numerischen Bibliotheken. Das mitgelieferte `privacy_lab.py` arbeitet mit
der Standardbibliothek und läuft auch ohne diese Pakete.

| Plattform | Portabler Start | Grafische Oberfläche |
|---|---|---|
| Linux | `sh launchers/run.sh sample --count 10` | `sh launchers/run.sh gui`, mit Tk |
| Windows | `powershell -File launchers/run.ps1 sample --count 10` | `powershell -File launchers/run.ps1 gui`, mit Tk |
| macOS | `sh launchers/run.sh sample --count 10` | `sh launchers/run.sh gui`, mit Tk |
| Android | Termux: `sh launchers/run.sh sample --count 10` | Native Vorschau-APK mit eingebettetem Python |

Installiere unter Windows Python mit Tk und einem verfügbaren `py`- oder
`python`-Befehl. Linux-Distributionen liefern Tk ggf. als eigenes Paket.
Unter macOS braucht auch die .app einen lokal installierten Python-Interpreter
mit Tk. Android mit Termux benötigt `pkg install python unzip termux-tools`.
Entpacke das ZIP ins private Termux-Home. Halte die SQLite-Datei außerhalb
des gemeinsam genutzten Android-Speichers.

Das DEB enthält Python-Code und Desktop-Starter. Das Windows-Setup installiert
benutzerbezogen; zusätzlich gibt es ein portables ZIP mit Windows-Startscript.
Beide verwenden vorhandenes Python. Das native macOS-App/DMG ist ad hoc
signiert, nicht notarisiert; auch hier wird vorhandenes Python/Tk benötigt.
Das AppImage-Rezept liefert einen x86_64-Launcher und Python-Code, keine
zusätzliche Python-Installation. `packaging/build.py termux DIST` baut
für die Standard-Termux-App ein `all`-DEB mit eigener Prefix-Struktur;
`pkg install ./DATEI.deb` installiert es in Termux, nicht auf Debian.
Die native APK enthält Python und SQLite für ARM64 und x86-64, arbeitet
im Vordergrund ohne Netzberechtigung und bietet Persona-Ideen, Privacy Lab,
Auskunftsvorlage und Persona Studio. Eigene Figuren lassen sich über die
Android-Dateiauswahl als ZIP exportieren und später importieren. App-interne
Daten bleiben bei einem Upgrade mit demselben Signierer erhalten; vor der
Deinstallation müssen sie exportiert werden. Android löscht die internen
Daten beim normalen Entfernen der App.

`loop` ist für eine fortlaufende lokale Terminal-Sitzung geeignet.
Unter Android kann das Betriebssystem Prozesse im Hintergrund beenden.
Für die optionale Wartung unter Linux existiert ein User-Timer, unter
Windows und macOS kann der gleiche Python-Befehl über die native
Aufgabenplanung gestartet werden. Der Snapshot startet keine Planung.

Die GitHub-Pipeline baut und testet auf Linux, Windows und macOS und erstellt
die Android-APK als Prüfartefakt. Eine produktive Veröffentlichung erfordert
zusätzliche Prüfungen, einen geeigneten Release-Schlüssel und Freigabe.
