# Privacy Shield & Absurdum — Architektur und Abnahme

## Verbindlicher Vertrag

Der Persona-Kern hängt weder von Schutzzustand noch von DNS, KI oder MCP ab.
Prevention vermindert Beobachtbarkeit; Obfuscation untersucht verbleibende
Profilbildung; Discovery und Datenrechte sind eigene Ebenen. Pakete und GUI
installieren keine Netzkomponente ungefragt. Die Begriffe **Kandidat**,
**installierte Regel**, **gemessene Blockade**, **Verdacht** und **experimentelle
Profilwirkung** sind nicht austauschbar.

| Invariante | Falsifizierbares Abnahmekriterium |
|---|---|
| Default = unverändert | Offline-Start und DNS-Vorschau ohne Verbindungen; Hosts/Resolver/VPN vorher–nachher unverändert; lokaler Persona-Start nutzbar. |
| Wirksamkeit | Filter an tatsächlichem System-Resolver: bekannter A- und AAAA-Endpunkt vorher erreichbar, unter Schutz nicht auf seinen ursprünglichen Dienst erreichbar; funktionierender Nicht-Treffer; nach Rollback wieder erreichbar. DNS-NXDOMAIN separat testen. |
| Einwilligung | Ohne Freigabe, mit falschem oder veraltetem Digest oder ohne Zusatzbestätigung für aggressiven Schutz kein System-Write. Scope, Profil, Diff, Backup und Folgen vorher sichtbar. |
| Fremde Änderungen | Fremde Einträge, Zeilenenden und Metadaten lesen/erhalten; Konflikt ablehnen; beim Entfernen nur eigenen Block entfernen. Backups lokal, privat und verifiziert. |
| Providerwahl | Beibehalten, frei wählbarer eigener Resolver, zwei ausdrücklich optionale AdGuard-Pfade, überspringen. Kein öffentlicher Fallback. Native Optionen und Einschränkungen pro Plattform anzeigen. |
| Offline/Keine Telemetrie | Keine SDKs und kein Codepfad für Upload von DNS-Verlauf, Suchverlauf, persönlichen Netzwerkdaten oder aktivem Persona-Zustand. Nur ausdrücklich gewählte Downloads. |
| Datenrechte/Obfuscation | Vorlagen lokal; reguläre Persona-, Studio-, Snapshot-, Benchmark- und MCP-Regressionen. Treatment, Kontrollarm, Insertion-Erkennung, Linkbarkeit und mögliche Verschlechterung separat berichten. |
| Veröffentlichung | Aufgelöste Rechte/Attribution, lokale rekursive Allowlist/Scans, native Plattform-CI am exakten Commit, geeignete Schlüssel, separates Go. Ein alter grüner RC gilt nicht für diesen Stand. |

## Implementierter Datenpfad

1. `shield.py` liest lokale Domain-/Hosts-Listen oder ausgewählte öffentliche
   HTTPS-Quellen nach Opt-in. Eine Bibliothek wird nicht vorausgesetzt; man kann
   ausschließlich eigene Dateien wählen. Der Compiler verwirft IP-Injektionen,
   URLs, Wildcards und ungeeignete IDNs; Browserregeln sind kein Hosts-Format.
   Unterstützt ist ein verlustfreier Teil des Python-IDNA-Codecs (kein
   umfassendes IDNA2008/UTS #46). Normalisierung, lokale Ausnahmen, Sicherheits-
   sperrausnahmen, Quellenzuordnung pro Domain, Eingabe- und Inhalts-SHA-256,
   UTC-Kompilierungszeit und gegenüber einem Vorgänger ein Regeldiff. Ein Hash ist
   Integrität, nicht Herausgebersignatur. Herkunft und Rechte: [SHIELD_SOURCES.md](SHIELD_SOURCES.md).
2. `shield_hosts.py` bietet dem installierten Linux-Helper eine einzige, feste
   Systemdatei. Vorschau und explizite Hash-Bestätigung binden exakte Eingabe und
   Ausgabe. Privilegierter Teil: kein Netzwerk, kein Plugin, kein Shell-Kommando,
   keine frei wählbaren Pfade, nur feste Sinkholes und kanonische Domänen. CLI
   erlaubt ausschließlich root-eigenen, nicht fremd beschreibbaren Code, `-I`,
   die feste Backup-Position und getrennte Risiko- und Profilzustimmung. Er erhält
   fremde Bytes/Owner/Mode/xattrs, lehnt Links und veränderte Marker ab und
   vergleicht den Zustand erneut vor einem atomaren Rename. Eine nicht
   kooperierende Root-Änderung genau zwischen Vergleich und Rename ist mit
   gewöhnlichem POSIX-Rename nicht atomar auszuschließen. Bei konkurrierenden
   Systemmechanismen nicht gleichzeitig schreiben. Auf Bind-Mounts oder
   unterstützungsarmen Dateisystemen kann die Aktivierung fehlschlagen.
3. Linux-Hosts (`0.0.0.0` und `::`) ist **Namensumleitung, keine Firewall**[1].
   Beide Nulladressen können unter Linux lokale Listener erreichen. Deshalb ist
   diese Methode ausdrücklich optional und braucht einen eigenen Warnhinweis;
   für eine echte negative DNS-Antwort den installierten Resolver bevorzugen.
   Direkte IP-Verbindungen, eigener Anwendungsresolver, verschlüsselte DNS-Pfade,
   Caches, gemeinsam genutzte Hosts, HTTP-Pfade und serverseitiges Tracking sind
   nicht zuverlässig mit Hosts filterbar. Der unveränderte vorhandene Resolver
   ist nicht automatisch ein unbekannter öffentlicher Fallback.
Der Notstopp des Clients ist im Datenprofil persistent. Neue DNS-Proben,
Browserübergaben, Snapshot-/Listenabrufe, MCP-Clientanfragen und Anfragen
an die lokale Modell-API prüfen die Sperre vor der Übergabe. Lesefehler im
vorhandenen Status sperren den Netzwerkpfad. Laufende Anfragen, der separat
installierte MCP-Server und OS-Netzverkehr liegen außerhalb dieses Vertrags.

4. `shield.py dnsmasq` erzeugt einen nicht installierten Adapter-Entwurf mit
   `address=/name/` (NXDOMAIN, **einschließlich Subdomains**[2]). Diese Semantik
   ist strenger als exakte Hosts-Namen. Bekannte essentielle Suffixe und
   Eltern davon sind geschützt, und Ausnahmen schützen ihre Eltern/Teilbäume
   vor neuen Regeln. Fremde Resolverregeln bleiben fremd; AdGuard/Pi-hole-Formate
   und deren Ausnahmesemantik sind nicht mit diesem Export gleichzusetzen.
5. `shield_setup.py` / `install_check.py --dns-setup` / Privacy Center erstellen
   eine lokale DNS-Vorschau: IPv4/IPv6, primär/sekundär, DoT-Hostname oder
   DoH-HTTPS-URL. Die optionalen DNS-Leseproben liefern nur Sicht der jeweiligen
   Schicht (ein Stub ist keine Übersicht über Upstreams). Es gibt **keinen**
   Setter und keinen stillen Verbindungstest. Vor einem manuellen Wechsel:
   momentane Adapter-/DHCP-/VPN-Konfiguration sichern; nur den gewählten
   Resolver testen, einschließlich eines privaten Namens und Standarddienstes;
   auf Policy-, Split-DNS-, VPN-Konflikte und Klartext-Fallback prüfen. Widerruf:
   in derselben nativen Oberfläche auf den festgehaltenen Ausgangszustand zurück.
6. `shield_discovery.py` importiert ausschließlich `domain<TAB>count`. Das ist
   Discovery-Einstieg, kein laufendes Capture, keine zeitliche oder prozessbezogene
   Kausalitätsanalyse. Ein Listenfund ist ein prüfbarer Hinweis. Neue Endpunkte
   werden nie automatisch vorgeschlagen oder gesperrt. Browser-Schutz,
   Berechtigungskontrolle, optionales natives Monitoring und lokales Gemma-Review
   sind getrennte, freiwillige Pfade.
7. `shield_worker.py` erstellt nach scope-gebundener Einwilligung wöchentlich
   neue **Kandidaten**. Die Einwilligung gilt nur für die genannten URLs und
   Profil-/Plattformauswahl. Fehler, keine Einwilligung, `STOP` oder geänderter
   Quellumfang aktivieren keine neue Regel. Alte Kandidaten bleiben erhalten.
   Der Bediener entscheidet getrennt über Installation und Aktivierung.

## Plattformstatus

| Plattform | Vorhandener Pfad | Offene native Integration |
|---|---|---|
| Linux | DNS-Plan, Hosts-Transaktion, dnsmasq-Export, GUI | Reale Netz- und Anwendungsprofile, Cache/Netzmanager-Matrix, optional nftables und Installer-Freigabe. |
| Windows | DNS-Plan/GUI und Hosts-Vorschau | Signierter beschränkter UAC-Helper außerhalb LocalAppData, NTFS-ACL/Reparse-Handling, DNS-Cache und Firewall, tatsächlicher Restore. |
| macOS | DNS-Plan/GUI und Hosts-Vorschau | Berechtigungen, Flags/ACL/xattrs, DNS-Cache, native Profilinstallation/Network Extension nur nach bestätigten Voraussetzungen. Apple dokumentiert DoT/DoH im DNS-Settings-Payload[13]. |
| Android | Native DNS-Auswahlvorschau, identischer Persona-Kern unverändert | Android Private DNS nimmt nativ einen DoT-Namen, keine generische DoH-URL im Standarddialog. DoH über passenden optionalen Client. Ein VpnService pro User/Profil, natives Consent-Gate und kein Ersatz eines aktiven VPN ohne Zustimmung[12]. Kein VPN- bzw. Root-Adapter in diesem Stand. |

Pi-hole ist ein eigenständiger DNS-Filter[10]; AdGuard Home ebenso[11]. NextDNS,
Unbound, Technitium, Blocky, Control D, eigene VPS-/LAN-Resolver, Firmen-DNS und
Router sind gleichberechtigte Optionen. Windows-Unterstützung für DoH ist
versions- und policyabhängig[14]; Linux DoT hängt vom aktiven Resolver ab[16].
Browser-Schutz (uBlock Origin oder etablierter nativer Schutz) ergänzt Hosts bei
kontextgebundenen Anfragen und hat andere Reichweite[9]. Remote-Resolver sind
Vertrauensstellen für DNS-Metadaten; Verschlüsselung ist keine Anbieterwahl.

## Qualitätsregelkreis und getrennte Bibliotheken

`OBSERVE → CLASSIFY → PROPOSE → TEST → VERIFY → APPLY`. Verifizierte Änderungen
mit genauem Scope, überprüftem Diff und ausdrücklicher Freigabe. Bei Fehlern:
`ROLLBACK → DIAGNOSE → REPAIR → RETEST`. Nachweis pro Regel/Kategorie:
Quellenbeleg, Kontrolle ohne Shield, Nicht-Treffer und Anwendungstest; keine
permanente Sperre aus alleiniger KI-Vermutung. Keine externe Suche aus Worker
oder DNS-Plan. Gemma optional lokal und mit minimierten technischen Eingaben.

**SCHRÖDINGER SHIELD** ist die getrennt lizenzierte, versionierte Regelbibliothek.
**SCHRÖDINGER ABSURDUM** ist die bestehende Persona-/Story-/Fragmentbibliothek.
Zwei getrennte Manifest-/Signatur- und Release-Kanäle; lokaler Compiler und
eigene Datenquellen bleiben auch ohne offiziellen Herausgeber nutzbar. Der
Persona-MCP bleibt read-only und ist optional; der separate öffentliche
Shield-Katalog ist ein Freigabeziel, nicht bereits aktiv. Keine Findergebnisse,
lokalen Ausnahmen oder personenbezogenen Verläufe in öffentlichen Snapshots.

## Sources

[1] https://man7.org/linux/man-pages/man5/hosts.5.html
[2] https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html
[9] https://github.com/gorhill/uBlock
[10] https://docs.pi-hole.net
[11] https://github.com/AdguardTeam/AdGuardHome
[12] https://developer.android.com/develop/connectivity/vpn
[13] https://support.apple.com/guide/deployment/dns-settings-payload-settings-dep86469ba99/web
[14] https://learn.microsoft.com/en-us/windows-server/networking/dns/doh-client-support
[16] https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html
