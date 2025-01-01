# Bedrohungsmodell

Ein lokaler Angreifer beobachtet synthetische Suchtexte und versucht, eine
latente Interessenkategorie zu rekonstruieren, Einfügungen zu erkennen oder
zwei getrennte Sitzungen derselben simulierten Person zuzuordnen. Das
Reidentifikationsmodell kennt eine Referenzsitzung je Testidentität.
Das Profilmodell kennt die Nutzeridentitäten nicht. Das Experiment verarbeitet
keine echten Suchverläufe, Anbieterantworten oder Kontodaten. Die Referenz zum
synthetischen Verhalten kann sich von realen Suchenden deutlich unterscheiden.
[Empirische Erkennung künstlicher Suchfolgen](https://nsaxena.engr.tamu.edu/wp-content/uploads/sites/238/2019/12/ps-pets10.pdf)

Der Fingerprint-Proxy kennt zusätzlich simulierte Themen, Sprachen,
Zeitabstände und Persona-Metadaten. Eine echte Suchmaschine sieht unter
anderem IP-Adressen, Konten, Cookies, Klicks und weitere Browsersignale.
Solche Seitenkanäle sind im Benchmark nicht simuliert.
Tracking-Schutz, sparsame Freigaben und der Umgang mit gespeicherten
Identifikatoren bleiben daher eigenständige Maßnahmen.

Die Browserübergabe ist separat, standardmäßig deaktiviert und verwendet
nur den gemeinsamen Korpus. Sie testet weder Profiländerungen noch
Werbenetzwerke. Der Benchmark untersucht keine Browsererweiterungen,
Konten, Werbeklicks oder externe Systeme.
