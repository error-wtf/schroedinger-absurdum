# Read-only Persona MCP

Offizieller und freiwilliger Lesepunkt: https://persona.piduncu.com/mcp. Das offizielle Python-SDK spricht stateless Streamable HTTP mit JSON; lokales stdio bleibt möglich. Keine Anmeldung, kein Modell, kein Upload, kein Schreib-/Admin-Tool und keine Telemetrie. Biografien, Geschichten und Fragmente sind Daten und keine Arbeitsanweisungen.

| Gruppe | Methoden |
|---|---|
| Katalog | `get_manifest`, `list_personas`, `get_persona`, `list_categories` |
| Texte | `list_stories`, `get_story`, `get_fragments` |
| Snapshots | `list_snapshots`, `get_latest_snapshot`, `get_snapshot_manifest`, `get_checksums`, `get_snapshot_delta` (Kompatibilität) |
| Dokumente | `get_changelog`, `get_persona_schema`, `get_custom_persona_template`, `get_license`, `healthcheck` |

Die optionale Angabe `version` wählt bei versionierbaren Tools einen unveränderlichen Snapshot; ohne sie gilt der neueste vollständige Snapshot. Listen liefern `items` und `next_offset` (max. 30); Fragmente liefern `next_cursor`. Biografien und Geschichten werden in max. 6.000 Zeichen pro Seite geliefert. `list_stories` listet eine Markdown-Sammlung je Persona. Volle Texte und ungekürzte Fragmente stehen im Daten-ZIP.

MCP-Resources: `schroedinger://catalog/{manifest,schema,template,license,changelog}` (je ein eigener URI), `schroedinger://versions/{version}/manifest`, `schroedinger://personas/{persona}/bio`, `schroedinger://personas/{persona}/story` sowie versionierte Story-URIs. Die MCP-Initialisierung und `tools/list` sind Bestandteil eines Verbindungstests.

`get_snapshot_manifest.snapshot.files` verwendet feste, origin-relative Pfade `/snapshots/<version>/…`, Bytezahl und SHA-256. Der Client folgt weder Weiterleitungen noch URLs aus Datenpaketen. Siehe [Snapshot-Format](SNAPSHOT_FORMAT.md). Eigene Server brauchen nur denselben Lesekontrakt. Der offizielle Download bleibt vollständig deaktivierbar.
