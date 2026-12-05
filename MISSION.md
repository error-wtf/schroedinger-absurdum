# Mission: Prevention first. Obfuscation second.

SCHRÖDINGER ABSURDUM ist ein lokal nutzbares Datenschutzwerkzeug und eine
Bibliothek fiktiver Personas. Der Kern hat zwei komplementäre technische
Aufgaben: Er verhindert vermeidbaren Abfluss verwertbarer Daten und untersucht,
ob und unter welchen Bedingungen sich aus verbleibenden Spuren weniger zuverlässig
auf eine Person schließen lässt. Obfuscation ersetzt niemals Tracking-Schutz.
Statische Regeln erkennen nicht alles; First-Party-, serverseitige und aus
mehreren Quellen zusammengeführte Profile bleiben auch dann möglich.

1. **Prevention:** anwendungs- und datensparsame Einstellungen, Browser-Schutz und
   etablierte Resolver/Filter; bekannte Telemetrie, Werbung, Analytics und
   kommerzielle Tracker gezielt blockieren. Updates, Zertifikatsprüfung und
   notwendige Anwendungsdienste nicht pauschal sperren. Crash-Berichte getrennt
   von kommerzieller Überwachung und mit eigener Einwilligung behandeln.
2. **Discovery:** unbekannte Verbindungen optional lokal untersuchen. Metadaten
   minimieren; keine Inhalte und keine heimliche TLS-Interception. Wiederholung,
   Drittanbieterstatus oder ein Listenfund sind Hinweise, keine Beweise.
3. **Obfuscation:** lokale fiktionale Personas, Rotation, Story-Arcs und
   Suchfragmente erhalten. Schutzwirkung gegen adaptive Profiler kontrolliert
   prüfen, auch mögliche Verschlechterung. Externe Schnittstellen nur bei
   dokumentierter Erlaubnis, informierter Freigabe, Budget und Abschalter.
4. **Data Rights:** DSGVO-Auskunft, Berichtigung, Widerspruch und Löschung dort
   unterstützen, wo Daten bereits gespeichert sind. Keine Ansprüche automatisch
   versenden und keine bestätigte Löschung ohne belastbaren Nachweis behaupten.

## Souveränität und Sicherheitszusage

Eigener DNS, eigene KI, eigene Personas, eigener MCP und eigene Bibliotheken sind
jederzeit möglich. Der netzlose Python-Snapshot braucht nichts davon. Voreinstellung
auf allen Plattformen: bestehende DNS-, VPN- und Router-Konfiguration unverändert.
AdGuard ist eine freiwillige Option, ebenso ERROR.WTF; kein versteckter öffentlicher
Fallback, keine erzwungene Installation und kein Produktivwechsel aus einem Plan.

Keine eigenen Tracking-SDKs, Analytics oder zentrale Speicherung von persönlichen
Netzwerkprotokollen, Suchhistorien oder Persona-Zuständen. Freiwillige Downloads und
bestätigt externe Suchen offenlegen, nicht als Telemetrie oder Anonymität tarnen.
Der öffentliche MCP ist ausschließlich lesend; keine privaten Schlüssel, Logs,
Konfigurationen oder Infrastrukturdetails im öffentlichen Projekt.

**Prevent what you can. Detect what you missed. Investigate what remains.
Exercise your data rights.** Der [Verifikationsvertrag](ARCHITECTURE.md) gilt für
jede Plattform und jede Aussage über eine Schutzwirkung.
