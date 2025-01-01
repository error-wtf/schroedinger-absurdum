# Shield: Quellen, Formate und Rechte

Geprüfter Quellenstand: 5. Dezember 2026. **Kompilieren für den Eigengebrauch ist
nicht gleich öffentliche Weiterverteilung.** Keine fremden Listen werden mit dem
Projekt oder unter dessen Lizenz gebündelt. Jede tatsächliche Weiterverteilung
braucht eine separate Lizenz-/Provenienzprüfung pro Datensatz/Version,
Attribution, Lizenztext und ggf. den entsprechenden Quellenstand.

| Quelle | Tatsächliche Rolle | Rechte / Einbaugrenze |
|---|---|---|
| HaGeZi Multi Light, Pro++, Native Tracker (Microsoft/Office, Apple, Samsung, Xiaomi, Huawei), TIF mini | Opt-in-Katalog. `wildcard/*-onlydomains.txt` als exakte Einträge verarbeitet, dadurch im Hosts-Adapter keine automatische Subdomain-Auswertung. Ausgewählte aktuelle Rohdaten samt Versionszeile und SHA-256 gelesen.[3] | Für publizierte Listen GPL-3.0; Lizenztext bei Weitergabe mitliefern. Zusammengesetzte Quellenrechte nicht still umetikettieren.[3] |
| StevenBlack Hosts | Import des Hosts-Formats möglich, kein Standardfeed. Sammelliste: Herkunft jeder Quelle prüfen, Kategorien nicht als exklusiv etikettieren.[4] | Projektlizenz MIT. Das ersetzt keine Prüfung von Zuschreibungs- und Upstream-Pflichten. |
| WindowsSpyBlocker | `data/hosts/spy.txt` gelesen (347 nichtleere Nicht-Kommentarzeilen im geprüften Stand). Kein Standardfeed; Update- und Extra-Sets nicht pauschal blockieren, pro Plattform und Dienst regressionsprüfen.[5] | Repo MIT; keine ungeprüfte Übernahme der Systemregeln. |
| OISD small / big | Optional beim bereits eingesetzten kompatiblen Filter; `big` umfasst `small`. Kein automatisches Bundling oder Umwandeln von Listensyntax.[6] | Auf geprüften Produkt-/Downloadseiten keine belastbare Weiterverteilungserlaubnis ermittelt. Offen, keine Publikation daraus. |
| EasyList / EasyPrivacy | Browser: URL-, Kontext-, Ausnahme- und Elementregeln benötigen einen kompatiblen Browserfilter. Der Compiler lehnt erkannte Browserlisten ab; nicht als Hosts importieren.[7] | Laut Projekt GPL-3.0-or-later oder CC BY-SA 3.0-or-later, sofern nicht anders angegeben. Extern referenzierte Quellen separat.[7] |
| AdGuard Content Blocking Filters | Browser/geeignete Filter-Engine, kein implizites Hosts-Mapping. AdGuard Home und Public DNS davon unterscheiden.[8][11][15] | Repo GPL-3.0; keine Kopie in SCHRÖDINGER. |
| uBlock Origin / Browser-Schutz | Nutzer aktiviert vorhandenen kompatiblen Schutz im Browser (keine erzwungene Installation).[9] | Externe Integration durch Konfiguration; Software und Listen haben jeweils eigene Lizenzen. |

Standard = Light (konservativer als Pro++, nicht fehlerfrei); Strong = Light plus
zum vorgeschlagenen Ziel passende Native-Feeds, soweit im Katalog vorhanden
(Linux hat keinen zusätzlichen Herstellerfeed); Aggressive = Pro++ und passende
Native-Feeds nach gesonderter Freigabe. Custom = eigene Dateien oder bewusst
gewählte geeignete Zusatzquellen. TIF mini ist separat opt-in in Custom/Aggressive;
keine inhaltlichen Kategorien über Herkunftsetiketten hinaus vortäuschen. Einzelne
Crash- und Telemetrie-Domains können sich Funktionen teilen. Sicherheits- und
Update-Ausnahmen sind bewusst konservativ, aber kein vollständiges Verzeichnis.

Lokale Hosts/Domain-Ausgabe übernimmt niemals beliebige externe IP-Mappings.
Nur die Herkunft bewusst gewählter Quellen bleibt im lokalen Snapshot; beim
öffentlichen Release ausschließlich inhaltlich freigegebene Daten ohne lokale
Ausnahmen. Eine Liste, ein NXDOMAIN und ein erfolgreicher Verbindungstest
belegen unterschiedliche Dinge.

## Sources

[3] https://github.com/hagezi/dns-blocklists
[4] https://github.com/StevenBlack/hosts/blob/master/license.txt
[5] https://github.com/crazy-max/WindowsSpyBlocker
[6] https://oisd.nl/downloads
[7] https://easylist.to/pages/licence.html
[8] https://github.com/AdguardTeam/AdguardFilters/blob/master/LICENSE
[9] https://github.com/gorhill/uBlock
[11] https://github.com/AdguardTeam/AdGuardHome
[15] https://adguard-dns.io/en/public-dns.html
