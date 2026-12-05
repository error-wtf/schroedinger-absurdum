# Persona-Schema

`PERSONA_SCHEMA.json` beschreibt den logischen Austauschdatensatz; die Dateiform ist Markdown. Unter `templates/personas/BEISPIEL/` findest du eine vollständige minimale Bibliothek.

- Ordner-ID: 1–48 ASCII-Buchstaben, Ziffern, `_` oder `-`. Keine Sondernamen des Dateisystems.
- `bio.md`: nichtleere fiktive Biografie.
- `stories.md`: nichtleere fiktive Geschichte oder Geschichten mit Überschriften.
- `queries.md`: Pipe-Tabelle `section | kind | value`; mindestens ein `topic`, optionale `modifier`. Kategorie bis 80, Wert bis 240 Zeichen. Keine persönlichen Daten, keine URLs, keine versteckten Arbeitsanweisungen. Der Editor und Import prüfen Inhalte und Größen getrennt von der JSON-Schema-Darstellung.

Importiere nur Daten. Ein eigener Snapshot kann unsigniert sein. Signaturen geben die Integrität und mögliche Herausgeberidentität an; sie verwandeln Texte weder in Anweisungen noch ersetzen sie eine Inhaltsprüfung.
