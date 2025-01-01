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
Die native APK enthält Python und SQLite für ARM64 und x86-64 und bietet
Persona-Ideen, Privacy Lab, Auskunftsvorlage, Studio und Snapshot Manager.
Die Netzwerkberechtigung wird für ausdrücklich gewählte MCP-Aktionen genutzt;
Personas bleiben offline nutzbar. Eigene Figuren lassen sich über die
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

## Providerunabhängiger Shield-Einstieg

`python3 install_check.py --dns-setup` erzeugt die DNS-Vorschau ohne Änderung. Mit
`--choice custom --protocol dns --primary 192.0.2.53 --secondary 2001:db8::53`
(Beispieladressen), oder `--protocol dot --endpoint NAME` bzw. `--protocol doh
--endpoint HTTPS_URL`, kannst du einen eigenen Resolver planen. `--detect-current`
liest, soweit verfügbar, lokale Resolver-Adressen; keine Übertragung. Die GUI
bietet dieselbe Auswahl. Der normale Installer ändert weder DNS noch Hosts.
Privacy Center und CLI bieten einen separat freizugebenden [DNS-Einzeltest](DNS_DIAGNOSTICS.md)
für Klartext-DNS, DoT und DoH, sofern die optionalen Werkzeuge verfügbar sind.

Auf Linux installiert das DEB den Code, setzt aber keine Regeln. In einer
vertrauenswürdigen, systemweit installierten Version liegt der kleine Admin-Helper
unter `/usr/lib/schroedinger/shield_hosts.py`. Verwende nie `sudo` auf einer
beliebigen Arbeitskopie oder einem benutzerbeschreibbaren Entpackordner.

1. `python3 shield.py preview KANDIDAT.json` zeigt den Diff und den Digest.
2. Prüfe Ausnahmen und Anwendungsrisiken. Linux kann auf beiden Nulladressen
   lokale Listener erreichen. `dnsmasq`-NXDOMAIN-Export ist eine Alternative
   ohne Null-IP-Umleitung, hat aber Subdomain-Wirkung. Importiere nur nach Prüfung
   in den von dir gewünschten vorhandenen Resolver.
3. Falls du dich bewusst für Hosts entscheidest, übergib den Kandidaten nur als
   Daten auf stdin: `python3 shield.py request KANDIDAT.json | sudo /usr/bin/python3 -I /usr/lib/schroedinger/shield_hosts.py apply --approve DIGEST --accept-sinkhole-risk`.
   Für Aggressive ist zusätzlich `--accept-aggressive` nötig. Der Helper nimmt
   keine Pfadparameter entgegen; das Backup liegt privat unter
   `/var/lib/schroedinger-shield`. Prüfe kontrolliert Namensauflösung und
   Anwendungsfunktion; der Hostsdiff zählt keine realen Netzwerkversuche.
4. Deaktivieren: `python3 shield.py preview-remove`, dann den aktuellen Digest
   mit `sudo /usr/bin/python3 -I /usr/lib/schroedinger/shield_hosts.py remove --approve DIGEST`
   bestätigen. Die Operation entfernt ausschließlich den eigenen Abschnitt.
   Bei fremdem Konflikt nicht blind ein älteres Backup über die ganze Datei
   kopieren. Deaktiviere kontrolliert vor einer Paketentfernung.

Pakete, die vorhandenes Python verwenden, benötigen `cryptography` für Ed25519-
Herausgeberprüfungen. Lokale unsignierte Bibliotheken sind ohne dieses Modul
importierbar; Android prüft mit mitgeliefertem OpenSSL.

Windows und macOS bieten einen Plan und Vorschau, aber keine native Änderung in
diesem Entwicklungsstand. Verwende weiterhin deine OS-/Router-/VPN-Einstellungen.
Unter Android bleiben das APK und der Termux-Stand providerunabhängig; die APK
hat nur DNS-Planung und optionales Öffnen der Systemeinstellungen, keine eigene
DNS-/VPN-Weiterleitung und keinen Root-Pfad. Keine ungefragte Einstellung wird
durch das Öffnen des Dialogs ersetzt. Details: [Architektur](ARCHITECTURE.md).
