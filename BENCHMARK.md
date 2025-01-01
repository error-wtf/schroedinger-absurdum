# Lokaler Forschungsbenchmark

Python 3.11 oder neuer für die versionierten Benchmark-Abhängigkeiten. Plane
die Installation der numerischen Bibliotheken ein, bevor du den Benchmark
offline startest. Der Persona-Generator braucht nur die Standardbibliothek
mit SQLite. Android mit Termux kann die Standardbefehle ausführen. Für den
Benchmark braucht auch Termux kompatible lokale NumPy-, SciPy- und
scikit-learn-Builds. Der Referenzlauf wurde unter Linux gemessen.

```sh
python -m pip install -r requirements-benchmark.txt
python engine.py benchmark --seed 20261205 --users 1000 --output benchmark_report.json
```

Der Referenzlauf simuliert zwei Sitzungen je Nutzer und weist jedem eine von
acht Interessenkategorien zu. Pro Basisanfrage stammt das Thema mit
Wahrscheinlichkeit 0,72 aus der zugewiesenen Kategorie und sonst aus einer
Gleichverteilung. Je Sitzung enthält CONTROL zwölf Basisanfragen. RANDOM,
PERSONA und TILT enthalten dieselben zwölf plus acht Einfügungen an denselben
Positionen. RANDOM mischt Wörter aus dem gemeinsamen Vokabular. PERSONA zieht
Themen aus dem bestehenden lokalen Persona-Korpus. TILT wählt aus den
überprüften Themenpools und gewichtet Profilunsicherheit und Signaturen.
MINIMIZATION zeigt als Zusatzarm nur vier zufällig ausgewählte Basisanfragen,
um den Einfluss geringerer Beobachtbarkeit zu vergleichen.
`privacy_audit.py` aus dem beigefügten Snapshot bleibt als eigenständige
einfache Referenz für Datenminimierung verwendbar.

Nutzer bleiben vollständig in einem der drei Splits. Auf Kalibrierungsnutzern
entstehen Referenzmuster und der Vorab-Detektor für den Optimierer. Auf
Trainingsnutzern lernen Textklassifikatoren, ein Clustering-Modell, ein
Sequenzmodell, ein Anomaliedetektor und ein Synthetic-Query-Detektor.
Das Text-Embedding verwendet eine lokal trainierte SVD. Ein Transformer
ist in dieser Fassung nicht enthalten.
Testnutzer liefern die Metriken. Ein zusätzlicher Profiler verwirft mutmaßlich
synthetische Zeilen. Der Report enthält die stärkste beobachtete Test-Accuracy
je Gruppe als deskriptive Obergrenze der getesteten Modelle.
Die Entscheidung verwendet für den statistischen Vergleich das vorab
festgelegte Modell mit Filter und behandelt beide Sitzungen eines Nutzers
als einen Block.

Für den Vergleich eines neuen Gewichtsprofils dienen
`--challenger-weights datei.json` und optional `--champion-weights datei.json`.
Die Dateien haben dieselbe Struktur wie `configuration.weights` im Report.
Ohne Champion-Datei gilt PERSONA als Referenz. Bei zwei TILT-Konfigurationen
nutzt der Lauf für beide dieselben Simulationszufälle und Kandidaten.
Der Gate-Test verlangt einen positiven unteren Rand des gepaarten
95-%-Bootstrap-Intervalls für die Accuracy-Abnahme, eine Abnahme auch
gegenüber dem stärksten beobachteten Angreifer und keine Verschlechterung
der festgelegten Schutzmetriken. Kleine Differenzen bei diesen Schutzmetriken
werden konservativ bewertet. Der Report enthält `promotion.decision`.
Der Benchmark ändert keine Konfiguration und startet keine externen Tests.
Für eine Freigabe nach Parameterentwicklung nutze einen zuvor unbenutzten Seed.

Die JSON-Datei dokumentiert Seed, Software- und Modellversionen, Optionen,
Git-Revision und Inhalts-Hash. Über `--git-commit SHA` kann ein eigener Checkout
seine Revision angeben. Ohne diese Angabe wird kein Commit aus einem
übergeordneten Verzeichnis übernommen. Für reproduzierbare Rundungen und
gleiche Laufzeitbedingungen nutze dieselben Bibliotheksversionen und
BLAS-Threads. Der Referenzlauf wurde mit einem BLAS- und einem OpenMP-Thread
erzeugt.

Die gemeinsame Population ist absichtlich klein und wird in Simulation und
TILT verwendet. Ergebnisse messen Verhalten unter diesen Annahmen. Veränderte
Populationen, Sprachen und Angreifer können die Rangfolge ändern.
[OB-PWS-Evaluationsrahmen](https://oaklandsok.github.io/papers/balsa2012.pdf)

Ein privater Supervisor kann den Report auswerten. Der Benchmark
entscheidet lokal über eine statistische Freigabe. Automatische
Gemma-Generierung, Hermes-Zeitpläne und die Veröffentlichung sind in
diesem Snapshot nicht eingerichtet.
