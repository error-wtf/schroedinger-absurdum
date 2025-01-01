# Föderation und Persona Studio

Eine Quelle kann der eingebettete Offline-Korpus, ein eigenes Persona-Paket
oder ein lesender MCP sein. Es gibt keine notwendige Verbindung zu ERROR.WTF.
Der optionale offizielle Lesepunkt ist https://persona.piduncu.com/mcp. Der
[Persona Snapshot Manager](SNAPSHOT_FORMAT.md) kann zwischen mehreren Bibliotheken wechseln.

Das Persona Studio der Desktop-App legt eigene Figuren im Datenordner unter
`custom_personas` an. Die gleichen Dateien lassen sich mit einem Editor
pflegen. Aus der CLI bearbeitet `persona_sources.py edit` eine Figur,
`persona_sources.py export` erstellt ein Daten-ZIP und `engine.py reindex`
lädt eigene Figuren in den lokalen Index. Offizielle Updates verwalten eine
separate Versionsbibliothek. Verwende eindeutige eigene Persona-IDs.

Der Quellen-Dialog kann getrennt offline speichern sowie nach Bestätigung
vom angegebenen, stateless JSON-MCP-Endpunkt lesen. Er lädt nur begrenzte,
geprüfte Persona-Dokumente, prüft Manifest und Pagination und schaltet den
Offline-Cache erst nach vollständiger Validierung frei. Ein fehlgeschlagenes
Update derselben Quelle lässt ihren letzten Cache aktiv. Eigene Personas
haben Vorrang, danach der offizielle Korpus und dann aktive Quellen nach
absteigender Priorität und Name. Das ändert die Browser-Positivliste nicht.
Eine Quellenauswahl sendet keine Suchverläufe oder eigenen Personas an Server.
MCP-Quellen sind kein Ersatz für einen signierten Herausgeber-Snapshot.
Die CLI unterstützt dieselbe Funktion über `persona_sources.py refresh NAME`.
Import/Export nutzt Daten-ZIPs mit drei Markdown-Dateien je Persona; Import
verweigert Kollisionen mit eigenen oder gebündelten IDs.

## Ältere signierte CLI-Pfade

Für separate lokale Administrator-Workflows kannst du ZIP, Signatur und Manifest
getrennt laden. Für die App ist der [Snapshot Manager](SNAPSHOT_FORMAT.md) der Standard. `fetch_snapshot.py` setzt
Downloads fort, wenn der Server einen stabilen ETag und Byte-Ranges liefert.
Gib die vertrauenswürdige PEM-Publikumsdatei separat an:

```sh
python snapshot_updates.py activate personas.zip manifest.json manifest.sig --key trusted-public.pem
python snapshot_updates.py status
python snapshot_updates.py rollback
```

Die Aktivierung prüft Ed25519-Signatur, Dateihashes, Größen, Schema und alle
enthaltenen Persona-Dateien. Der zuerst benutzte separat vertraute Schlüssel
wird im Update-Speicher gepinnt. Versionen sind dreiteilig; ein neues Ziel
muss neuer als der aktive Stand sein. Ein identisches Paket ist idempotent.
Delta-ZIPs tragen nur geänderte Dateien. `sign --base-manifest DATEI
--base-signature DATEI` bindet ein Delta an Version und Manifest-HASH seiner
Basis; `--remove MEMBER` kann entfernte Dateien deklarieren. Der Client
prüft zusätzlich die gespeicherten Basisbytes und alle rekonstruierten
Zielbytes. Der Umschaltzeiger wird erst nach gesicherter Bereitstellung
transaktional geschrieben; Rollback greift auf den Vorgänger zurück. Eine
v1-Bibliothek braucht vor Deltas zunächst ein v2-Vollpaket. Eigene Daten
und ihr abgeleiteter Index liegen außerhalb der Versionsbibliothek.
Schlüsselrotation und eine öffentliche Vertrauenskette sind getrennte
Freigabeschritte. Keine automatische Publikation.
