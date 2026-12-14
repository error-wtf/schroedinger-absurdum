# Datenschutzmetriken

- **Accuracy und Macro-F1** messen die Klassenzuordnung. Macro-F1 gewichtet alle Kategorien gleich.
- **Cross-Entropy, Top-1 Confidence und Shannon-Entropie** beschreiben die Modellposterioren. Eine niedrige maximale Wahrscheinlichkeit allein bedeutet keine niedrige Trefferquote.
- **Mutual Information** misst die empirische Abhängigkeit zwischen wahrem Thema und vorhergesagtem Label in Nats. Die Größe ist ein beobachtbares Maß dieses Angriffs, keine Schätzung der gesamten Information in der Historie.
- **Synthetic Detection ROC-AUC** bewertet die Rangfolge synthetischer und simulierter Basisanfragen. Bewertet wird die Distanz zu 0,5. CONTROL und MINIMIZATION haben keine eingefügten Beispiele und damit keinen AUC-Wert. Isolation Forest liefert zusätzlich einen Anomalie-AUC.
- **Reidentification Accuracy** ist die Top-1-Zuordnung zweier getrennter Sitzungen unter gleichmäßiger Auflösung von Gleichständen. Query- und Session-Linkability sind getrennte AUCs aus Textähnlichkeiten für gleiche und verschiedene Nutzer.
- **Themenverteilung und KL** vergleichen die beobachteten Themen mit der geglätteten Basisverteilung der Trainingsgruppe. Query Diversity ist der Anteil verschiedener Texte an allen Anfragen.
- **Unique-pattern score** ist der Anteil einzelner Signaturen aus Themenfolge, Textlänge, Zeitklasse und Sprache. Für lange Sitzungen kann er saturieren.
- **Fingerprint-Score** verwendet die inverse Kalibrierungshäufigkeit von Thema, Themenübergang, Zeitklasse, Sprachwechsel mit Textlänge und internen Persona-Übergängen. Hinzu kommt der Anteil identischer Zeitabstände. Die Größen sind Konventionen der Simulation, keine absolute Identifizierungswahrscheinlichkeit.
- **Sensitivity exposure** zählt im simulierten Alt-Korpus deklarierte sensible Abschnitte. Ungeprüfte Einfügungen werden separat und konservativ anhand der Positivliste gezählt. Beide Größen betreffen die Simulation. Der Benchmark sendet keine Anfragen.
- **Privacy gain** ist CONTROL-Accuracy minus TILT-Accuracy gegenüber dem jeweils stärksten beobachteten Profiler. Die Freigabe vergleicht TILT mit dem aktuellen Champion.

Der Tilt-Score berechnet lokale Entropieänderung und die Abnahme punktweiser
Evidenz in einem festen kategorialen Profilmodell. Letztere ist ein
Surrogat für den Beitrag eines Kandidaten zur Informationsleckage.
Eingehende Häufigkeit, geschätzte Erkennbarkeit, Positivliste, Wiederholung
und lexikalische Natürlichkeit wirken als weitere Terme. Natürlichkeit
nutzt Vokabularabdeckung und Länge. Eine semantische oder sprachliche
Validierung anhand echter Suchdaten ist noch offen.

## Verdünnungsmodell und unabhängige Forschungsinspiration

Neben **FrankOS** dokumentiert das Privacy Research Lab auch das im November 2026 vorgestellte Projekt von **Sogen Handa** (~600 Mio. synthetische Datensätze als wirtschaftliches Gegengewicht zu gestohlenen Datensätzen):
- **Theoretischer Mischungsanteil:** `q = N_real / (N_real + N_synthetisch)` (z. B. `q = 0,5` bei gleicher Anzahl echter und synthetischer Datensätze). Dieses einfache Mischungsmodell berücksichtigt weder Erkennbarkeit noch Filtermechanismen oder reale Marktpreise.
- **Informationstheoretische Perspektive für SCHRÖDINGER:** Maßgeblich für kommerzielles Profiling ist die gegenseitige Information `I(X; Y) = H(X) - H(X | Y)` zwischen tatsächlicher Identität `X` und beobachtbarem Datenprofil `Y`.
- Quellen: [Tom's Hardware](https://www.tomshardware.com/tech-industry/cyber-security/japanese-artist-creates-600-million-fake-records-with-ai-to-poison-the-well-of-stolen-data-sold-online-spoof-database-hosted-on-deliberately-flimsy-website-envision-every-country-having-fictional-information-in-the-future), [TechRadar](https://www.techradar.com/pro/security/flood-cybercriminals-out-of-the-system-japanese-artist-baits-hackers-with-600-million-fake-personal-records-hosted-on-a-vulnerable-website-to-devalue-stolen-data), [TechSpot](https://www.techspot.com/news/114827-japanese-developer-creates-deliberately-vulnerable-website-filled-600.html).
