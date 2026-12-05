# Private Wartung: lokale Entwürfe und Review

Der gemeinsame Persona-Kern (`engine.py`) benötigt weder ein Modell noch Hermes.
Das optionale Wartungsprogramm spricht ausschließlich die lokale Ollama-Adresse
127.0.0.1 an. Es akzeptiert kein Cloud-Modell als Ersatz für `gemma4:12b`.
Einen Ressourcenfehler nicht durch Umgehen eines GPU-/Desktop-Guards beheben.
HTTP-503 mit `gpu_budget`, `gpu_lease_busy` oder `gpu_desktop_reserve` ist ein
Ressourcenblocker, kein fehlendes Modell und kein erfolgreicher Entwurf.

## Bounded Wochenjob

```
python weekly_worker.py --storage WARTUNG generate --limit 1 --budget 60 --timeout 45
python weekly_worker.py --storage WARTUNG supervise
```

Jede fertige und validierte Zeile wird einzeln in SQLite committed. Ein zweiter
Job erhält denselben exklusiven SQLite-Lock nicht. Ein Neustart überspringt
vorhandene Persona/Edition/Modell-Zeilen. Die Seeds hängen von Kalenderwoche und
Persona ab, nicht von der Zahl bereits erledigter Figuren. Inhaltsgleiche Entwürfe
werden auch bei verschiedenen Personas, Wochen und Modell-Digests nicht erneut
gespeichert. Das Budget umfasst Modell-Metadaten und begrenzt Netzwerk-Timeouts;
es ist kein Betriebssystem-Hardkill und kann laufende Adapter ohne kooperative
Timeout-Unterstützung nicht präemptiv unterbrechen.

## Hermes/maintainer bewertet, nichts veröffentlicht automatisch

Hermes liest `supervise` und die lokalen `proposals.sqlite3`-Einträge. Prüfung:
Schema/Längen, keine persönlichen oder gefährlichen Inhalte, Fiktion kenntlich,
sprachliche Brauchbarkeit, Quellen-/Persona-Passung, keine Wiederholung. Eine
Denylist allein ist KEIN vollständiger Sicherheitssnachweis. Ein verantwortlicher
lokaler Prüfer trägt die Entscheidung mit Begründung ein:

```
python weekly_worker.py --storage WARTUNG review EDITION MODELL_DIGEST PERSONA --decision approve --reviewer Hermes-maintainer --reason "Inhalt tatsächlich gelesen und geprüft; konkrete Begründung hier"
python weekly_worker.py --storage WARTUNG export EDITION MODELL_DIGEST kandidat.zip --reviewed
```

Die Freigabe ist an den SHA-256-Hash des validierten Inhalts gebunden. Nach
Inhaltsänderung, ohne Freigabe oder bei Ablehnung scheitert der Export. Ein
`--reviewed`-Flag allein reicht nicht. Prüfername und Begründung sind lokale
Nachvollziehbarkeit, keine kryptographische Authentifizierung: Wer Schreibzugriff
auf die private SQLite-Datei hat, gehört bereits zur administrativen Vertrauenszone.
Die Datei gehört niemals in den öffentlichen Read-only-MCP-Container.

Der Export ist ein UNSIGNIERTER Kandidat, keine aktive Bibliothek. Mit
`export … --reviewed --persona ID` können nachweislich einzeln freigegebene
Figuren gewählt werden, ohne abgelehnte Entwürfe derselben Woche mitzunehmen.
Für die spätere
Aktivierung gilt getrennt die Herausgeber-Signaturprüfung. Produktionsschlüssel
gehören nicht in das Projekt; Testschlüssel sind keine Produktionsfreigabe.

## Testevidenz richtig lesen

Die Worker-Unit-Tests verwenden explizite synthetische Adapter und Fehler-Injektion
für Lock, Checkpoint, Restart, Budget, Duplikate und Review-Bindung. Sie beweisen
keine stattgefundene Gemma-Generierung. Dafür ist ein separater tatsächlicher
`generate`-Lauf mit Modell-Digest, validiertem Entwurf und lokaler Nachprüfung nötig.
Ein wegen Ressourcenknappheit abgebrochener echter Lauf bleibt BLOCKED.

Benchmark-Ergebnisse sind lokale Simulationen, keine Garantie über Suchmaschinen
oder Datenbroker. Ein abgelehnter Challenger blockiert nicht den Softwarebau;
aktive Gewichte und historische Ablehnungen bleiben unverändert.
