# SCHRÖDINGER ABSURDUM · 0.9.0-rc.3 (Release Candidate)

DATA BROKER OBFUSCATION & DIGITAL SELF-DETERMINATION TOOL · [English](README.md) · [Italiano](README.it.md) · [Download Center](DOWNLOADS.md)

![WHO ARE YOU?](assets/who-are-you.png)

**Be the person you want to be.** Dein Suchverlauf ist nicht deine Biografie.
SCHRÖDINGER ist eine lokale Werkstatt für fiktive Personas und ein
Datenschutzexperiment: Wie zuverlässig kann ein Profiling-Modell aus
Suchspuren auf die Interessen einer Person schließen? Der Python-Snapshot
kommt ohne Konto und ohne KI-Modell aus.

Inspiration: [FrankOS](https://www.youtube.com/watch?v=1PLPBU5DYVk) (kein proprietärer Code übernommen). [Be who you want!](https://www.youtube.com/watch?v=gy-tX4wWs5I)

## Privacy Shield und DNS Setup

**Zuerst verhindern, dann untersuchen und ergänzend verschleiern.** Die vier
Ebenen sind Tracking-Schutz, optionale lokale Discovery, Persona-Obfuscation
und Datenrechte. Kein Schutzfilter erkennt alle gegenwärtigen oder zukünftigen
Trackingmechanismen. Weitere Grenzen und Tests: [Architektur](ARCHITECTURE.md)
und [Mission](MISSION.md).

Im Privacy Center und bei `python3 install_check.py --dns-setup` ist
**Bestehenden DNS unverändert beibehalten** vorausgewählt. Wähle auf Wunsch
„Eigenen DNS“ (z. B. Pi-hole, AdGuard Home, NextDNS, Unbound, Technitium, Blocky,
Control D, Router/Unternehmensnetz oder eigenen Server), öffentliche AdGuard-DNS
als freiwillige Option, AdGuard-Home-Anleitung oder „Überspringen“. Die Vorschau
ändert nichts, installiert nichts und hat keinen öffentlichen Fallback. Für
IPv4/IPv6, DoT und DoH zeigt sie plattformspezifische Hinweise statt stiller
Herabstufung. Personas funktionieren in jedem Fall offline.

`python3 shield.py sources` zeigt die Quellenauswahl offline. Beispiel für eine
eigene Domainliste, ohne Download oder Systemänderung:

```sh
python3 shield.py compile --profile custom --local meine-domains.txt --output shield-candidate.json
python3 shield.py preview shield-candidate.json
```

Mit `--allow ausnahmen.txt` werden exakte lokale Ausnahmen berücksichtigt.
Der Kandidat enthält Quellen, Prüfsummen und Version; installierte Regeln sind
keine gemessenen Blockaden. Der Linux-Helper bleibt ohne Systemberechtigung und
explizite Freigabe inaktiv. Die Nulladressen des Hosts-Modus können lokale
Dienste erreichen; alternativ liefert der optionale `shield.py dnsmasq`-Export
negative Antworten im vorhandenen dnsmasq, wenn du ihn nach Prüfung importierst.
[Bedienung und Plattformgrenzen](PLATFORMS.md) · [Quellen und Rechte](SHIELD_SOURCES.md).

Der [freiwillige DNS-Einzeltest](DNS_DIAGNOSTICS.md) nutzt genau die bestätigte
Zieladresse. Er unterstützt Klartext-DNS, DoT und DoH mit optionalen Werkzeugen;
verschlüsselt wird das Zertifikat für den gewählten Namen geprüft. Es gibt keinen
Fallback und keinen DNS-Wechsel. Eine gültige Antwort ist kein Filterbeweis.
AdGuard Family ist eine separat auswählbare Option, niemals der Standard.

Die Android-App zeigt DNS-Auswahl und Plan, startet kein VPN und ändert keinen
Resolver. Auf Android 9+ kann sie einen geprüften DoT-Host zum Kopieren anbieten
und auf ausdrücklichen Klick die Netzwerkeinstellungen öffnen. Den vom OS
sichtbaren Private-DNS-Status zeigt sie nur auf Abruf. Windows und macOS haben Vorschau, aber noch keinen freigegebenen
privilegierten Schreibpfad. Der optionale öffentliche Persona-MCP verteilt ausschließlich
freigegebene Persona-Daten, keine Shield-Logs oder persönlichen Regeln. Keine
eigene Telemetrie oder zentrale Nutzerspur.

## Was hier „Obfuscation“ bedeutet

Obfuscation meint hier die Verschleierung von **Suchspuren**, nicht von
Quellcode: In einer Simulation werden zusätzliche, erfundene Suchanfragen
in einen Verlauf eingefügt, ohne die ursprünglichen Einträge zu entfernen.
Ein Modell könnte etwa aus vielen Anfragen zu Fahrradreparaturen ein
Interesse am Radfahren ableiten. Was passiert mit dieser Zuordnung, wenn
im selben Verlauf auch Anfragen zu Sternbeobachtung und Papierkunst stehen?
Zusätzliche Anfragen können die Zuordnung erschweren, aber auch ein neues,
wiedererkennbares Muster erzeugen. Das ist der Gegenstand des Experiments,
kein versprochener Effekt.

**Datenminimierung** setzt anders an: Der Beobachter bekommt von Anfang an
weniger vom Verlauf zu sehen, statt mehr Anfragen zu sehen. SCHRÖDINGER
prüft beide Ansätze getrennt.

## Was du damit machen kannst

- **Personas erkunden und erfinden.** Aus den Suchfragmenten von 48
  mitgelieferten Personas kombiniert `sample` lokale Suchideen. Mit
  `--story` kommen Epoche, Welt und Erzählmodus als Rahmen hinzu. Im
  [Persona Studio](FEDERATION.md) kannst du eigene Figuren mit Biografie,
  Geschichten und Suchfragmenten anlegen und als ZIP austauschen.
- **Profiling offline untersuchen.** Das Privacy Lab misst an simulierten
  Daten, wie sich weniger sichtbare Ereignisse auf die Klassifikation
  auswirken. Der [Modellbenchmark](BENCHMARK.md) vergleicht eine unveränderte
  Kontrollgruppe, Datenminimierung und drei Arten von Einfügungen: zufällige
  Wortkombinationen, Persona-Themen und gezielt ausgewählte Phrasen aus
  einem geprüften Themenpool (`TILT`). Er prüft, wie gut Modelle Interessen
  zuordnen, Einfügungen erkennen und Sitzungen derselben simulierten Person
  zuordnen können. Er liest keine echten Suchverläufe und sendet nichts.
- **Bibliothek und Datenrechte nutzen.** Du kannst die Persona-Bibliothek
  optional [selbst hosten und lesend über MCP bereitstellen](SELF_HOSTING.md).
  Der [DSGVO-Assistent](DATA_RIGHTS.md) erzeugt lokale Vorlagen für Auskunft,
  Berichtigung, Löschung, Einschränkung, Empfängermitteilung, Widerspruch gegen
  Direktwerbung und Beschwerde. Er verwaltet keine Fälle und versendet keine Anträge.

## Was lokal bleibt

`sample` und `loop` geben Ideen aus, ohne sie an eine Suchmaschine zu senden.
Der lokale Scheduler (`engine.py runtime`, GUI „Lokaler Betrieb“) speichert
Start/Pause/Stop/Fortsetzen und jeweils die letzten zwei Kandidaten in SQLite.
Der Notstopp sperrt weitere Scheduler-Ticks und neue Anfragen aus diesem
Clientprofil: Browserübergabe, DNS-Test, Quellenabruf, Snapshot-Download und
lokale Modell-API. Auch nach einem Neustart bleibt er gesetzt. Er ist keine
Betriebssystem-Firewall und kann bereits übergebene oder laufende Anfragen nicht
zurückholen. Der separat installierbare Read-only-MCP ist ein eigener Dienst.
`runtime serve` ist ein optionaler Vordergrunddienst, kein Autostart.
Die optionale Browserübergabe ist standardmäßig gesperrt: `engine.py open
--allow-external` zeigt eine einzelne Phrase aus einer
[separaten Positivliste](SENSITIVITY_POLICY.md) an und öffnet die Suche erst
nach Bestätigung. Sie übernimmt keine Texte aus dem eigenen Persona-Korpus
und misst keine Profiländerung. Anbieter und Browser können die bestätigte
Suche wie gewohnt verarbeiten, etwa zusammen mit Cookies oder Kontodaten.

Das Projekt macht dich nicht anonym und löscht keine existierenden Profile.
Was der Benchmark misst, gilt für seine simulierten Daten und Modelle, nicht
als Nachweis einer Wirkung auf Suchmaschinen, Werbenetzwerke oder
Datenbroker. Siehe [Bedrohungsmodell](THREAT_MODEL.md) und
[Sicherheit](SECURITY.md).

## Schnellstart

```sh
python3 -X utf8 engine.py sample --count 10 --story
python3 -X utf8 engine.py gui
python3 -X utf8 privacy_lab.py
```

[Plattformen und Installation](PLATFORMS.md) · [Messgrößen](PRIVACY_METRICS.md)

## Persona Snapshot Manager

![Snapshot Manager mit ausgeschalteter offizieller Quelle](assets/persona-snapshot-manager.png)

Offizieller, standardmäßig deaktivierter MCP: https://persona.piduncu.com/mcp.
Der Client lädt nie automatisch Daten. Vorschau, Download, Signaturprüfung,
Installation und Aktivierung sind getrennte Aktionen. Eigene Bibliotheken und
Persona-Studio-Änderungen bleiben erhalten. Eigene DNS-Anbieter, KI-Modelle,
Personas, Snapshots und MCP-Server sind gleichberechtigt. Kein Cloudzwang; der
Offline-Modus sperrt neue App-Anfragen. [FAQ](FAQ.md) · [Download Center](DOWNLOADS.md).

Quellstruktur: `personas/` enthält eingebettete Offline-Daten, `templates/`
Beispiele, `snapshot_manager.py` die lokale Bibliotheksverwaltung,
`self-hosting/` den unabhängigen Lesedienst, `android/` den nativen Adapter und
`packaging/` sowie `tests/` den Release- und Testpfad. Siehe [Format](SNAPSHOT_FORMAT.md).

Herausgeber der offiziellen Persona-Snapshots ist ERROR.WTF.
Copyright © 2026 Lino Casu. [Anti-Capitalist Software License v1.4](public-release/LICENSE).

Verifizierte Downloads (Vorabversion): [Linux DEB](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/schroedinger-absurdum_0.9.0-rc.3_all.deb) · [Linux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Linux-x64-Portable.zip) · [Windows Setup](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Setup.exe) · [Windows ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Windows-x64-Portable.zip) · [Termux ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Android-Termux.zip) · [macOS ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-macOS-Portable.zip) · [Full Offline ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Full-Offline.zip) · [Self-Hosting ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-MCP-SelfHosting.zip) · [Source ZIP](https://github.com/error-wtf/schroedinger-absurdum/releases/download/v0.9.0-rc.3/SCHROEDINGER-ABSURDUM-0.9.0-rc.3-Source.zip).

[Echte Bildschirmfotos der RC.3](SCREENSHOTS.md).
