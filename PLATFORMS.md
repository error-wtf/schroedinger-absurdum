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
dieselben Dateien benutzerbezogen und verwendet vorhandenes Python. Für macOS
erzeugt die Pipeline ein DMG auf einem macOS-Runner. Das AppImage-Rezept setzt
`appimagetool` sowie auf dem Ziel vorhandenes Python/Tk voraus. Die native APK
enthält Python und SQLite für ARM64 und x86-64. Sie arbeitet im Vordergrund,
ohne Netzberechtigung, und zeigt lokale Persona-Ideen, den Standardbibliothek-
Benchmark und eine Auskunftsvorlage. Den vollen CLI- und Quellenumfang bietet
Android über Termux.

`loop` ist für eine fortlaufende lokale Terminal-Sitzung geeignet.
Unter Android kann das Betriebssystem Prozesse im Hintergrund beenden.
Für die optionale Wartung unter Linux existiert ein User-Timer, unter
Windows und macOS kann der gleiche Python-Befehl über die native
Aufgabenplanung gestartet werden. Der Snapshot startet keine Planung.

Die GitHub-Pipeline baut und testet auf Linux, Windows und macOS und erstellt
die Android-APK als Prüfartefakt. Eine produktive Veröffentlichung erfordert
zusätzliche Prüfungen, einen geeigneten Release-Schlüssel und Freigabe.
