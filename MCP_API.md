# Read-only Persona MCP

Der Server nutzt das offizielle Python-SDK. Lokales stdio ist der Standard.
Streamable HTTP verbindet sich mit `/mcp`.

| Gruppe | Methoden |
|---|---|
| Katalog | `get_manifest`, `list_personas`, `list_categories` |
| Texte | `get_persona`, `list_stories`, `get_story`, `get_fragments` |
| Snapshots | `get_snapshot_manifest`, `get_snapshot_delta`, `get_checksums` |
| Projekt | `get_changelog`, `get_license`, `healthcheck` |

Standardressource: `schroedinger://catalog/manifest`.
Templates: `schroedinger://personas/{persona}/bio` und
`schroedinger://personas/{persona}/story`. Text ist auf 6.000 Zeichen pro
Seite begrenzt. Listen und Fragmente liefern bis zu 30 Einträge und einen
Folgeoffset bzw. Cursor. Der Index berücksichtigt bis zu 10.000
Tabellenzeilen pro Persona. Große Archive werden separat bereitgestellt.
Es gibt keine Eingabe für lokale Dateipfade oder Operation zum Schreiben,
Ausführen, Weiterleiten oder Starten von Modellen.
