# Föderation und Persona Studio

Eine Quelle kann der eingebettete Offline-Korpus, ein eigenes Persona-Paket
oder ein lesender MCP sein. Es gibt keine notwendige Verbindung zu ERROR.WTF.
Der vorgesehene offizielle Lesepunkt ist
[schroedinger.piduncu.com/mcp](https://schroedinger.piduncu.com/mcp).
Diese Dokumentation bestätigt keinen Produktionsbetrieb.

Das Persona Studio der Desktop-App legt eigene Figuren im Datenordner unter
`custom_personas` an. Die gleichen Dateien lassen sich mit einem Editor
pflegen. Aus der CLI bearbeitet `persona_sources.py edit` eine Figur,
`persona_sources.py export` erstellt ein Daten-ZIP und `engine.py reindex`
lädt eigene Figuren in den lokalen Index. Offizielle Updates verwalten eine
separate Versionsbibliothek. Verwende eindeutige eigene Persona-IDs.

Der Quellen-Dialog speichert HTTPS-Adressen und zeigt die Liste. Über
`persona_sources.py source NAME URL --priority 70` oder `--disabled`
lässt sich die lokale Reihenfolge und der Aktivstatus hinterlegen. Die
Registry startet keine Verbindung. Für selektive Abfragen wird die URL
in einem MCP-Client ausdrücklich eingerichtet. Eine Änderung der Quelle
ändert weder den aktiven lokalen Snapshot noch die Browser-Positivliste.

Lade ZIP, Signatur und Manifest getrennt über deinen GitHub-Release oder
eine selbst gewählte statische HTTPS-Quelle. `fetch_snapshot.py` setzt
Downloads fort, wenn der Server einen stabilen ETag und Byte-Ranges liefert.
Gib die vertrauenswürdige PEM-Publikumsdatei separat an:

```sh
python snapshot_updates.py activate personas.zip manifest.json manifest.sig --key trusted-public.pem
python snapshot_updates.py status
python snapshot_updates.py rollback
```

Die Aktivierung prüft Ed25519-Signatur, Dateihashes, Größen, Schema und alle
enthaltenen Persona-Dateien. Sie baut zuerst einen neuen SQLite-Index und
schaltet den lokalen Versionszeiger transaktional um. Der
MCP kann Unterschiede zweier konfigurierter Manifeste auflisten. Die
Anwendung übernimmt vollständige signierte Daten-ZIPs. Automatische
Delta-Anwendung, automatische Schlüsselrotation und TUF sind weitere
Härtungsschritte.
