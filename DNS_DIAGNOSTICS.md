# DNS-Diagnose / DNS diagnostics / Diagnostica DNS

Standard: Bestehende DNS-Konfiguration unverändert beibehalten. Die Vorschau und lokale Erkennung senden keine Abfrage. In Privacy Center → DNS Setup kannst du, unabhängig von der Persona-Funktion, genau einen Resolver für einen Einzeltest auswählen und Ziel-IP, Port, Transport und Testname bestätigen. Du kannst abbrechen. Der Test installiert nichts und setzt weder Geräte-DNS noch Private DNS oder VPN um. Auf Android bietet die APK einen Entwurf und das freiwillige Öffnen der Systemeinstellungen, keinen eigenen DNS-Test. Termux kann die CLI verwenden, sofern die passenden Werkzeuge verfügbar sind.

Default: keep your current resolver. The desktop and CLI diagnostics send a single explicitly approved test query, not an OS setting change. A successful response does not prove real-world tracking is blocked. Encrypted tests use the chosen numeric address, certificate verification and no fallback. The Android APK provides the configuration preview, not the probe.

Impostazione predefinita: mantieni il DNS attuale. Il test desktop/CLI richiede un consenso separato e non modifica il sistema. Le modalità cifrate verificano il certificato e non usano resolver di riserva. L’APK Android mostra l’anteprima delle impostazioni, senza eseguire il test.

## Werkzeuge (freiwillig)

- Klartext: `dig` (BIND), feste IP, UDP, kein Suchpfad, kein TCP-Retry und kein Ersatzserver.
- Verschlüsselt: Python ab 3.11 und das exakt gepinnte dnspython-Wheel (`python -m pip install --require-hashes --only-binary=:all: -r requirements-dns.lock`, in der eigenen virtuellen Python-Umgebung). DoH benötigt zusätzlich einen gepflegten `curl` ab 8.4 mit HTTPS. Nichts davon wird automatisch installiert.
- DoT prüft den gewählten Hostnamen und die Vertrauenskette. DoH behält HTTPS-URL, Pfad, Port, SNI und HTTP-Authority bei, verbindet aber nur zur freigegebenen numerischen IP. Antworten sind begrenzt; Proxy-Umgebungsvariablen und Redirects werden nicht verwendet. Eine nicht erreichbare IP oder ein Zertifikatsfehler löst keinen Ersatzversuch aus.

## CLI

`python3 install_check.py --dns-setup` erzeugt die Standardvorschau. `python3 install_check.py --dns-setup --choice adguard-family --protocol dot` zeigt nur den ausdrücklich gewählten Family-Entwurf. `--detect-current` liest lokale Einstellungen, erkennt aber nicht alle VPN-, Router- oder Split-DNS-Regeln.

Für einen eigenen Resolver gib `--choice custom --protocol dns|dot|doh` und `--primary IP` an; bei DoT/DoH zusätzlich `--endpoint` mit dem vorgesehenden Hostnamen bzw. der HTTPS-URL. Die IP muss bereits bekannt sein: Die App löst den Host zur Vorbereitung nicht über einen anderen DNS-Dienst auf. Gib erst nach Prüfung des Plans `--probe-resolver IP --approve-dns-probe` hinzu; dieser Befehl sendet genau die feste Testfrage `example.org A`. Eine leere Antwort liefert Exit-Code 1, Ablehnung oder ungültige Auswahl Exit-Code 2. Die Antwort belegt weder einen Wechsel des System-DNS noch die Wirkung von Blocklisten, Browser-DoH oder VPN-Routing. Offline-Modus und App-Notstopp unterbinden neue Tests.

## Öffentlicher AdGuard DNS

AdGuard ist ein unabhängiger Drittanbieter. Default und Family sind getrennte, freiwillige Optionen; Family kann zusätzliche Inhaltsfilter und Safe Search aktivieren. Öffentlicher AdGuard DNS übernimmt keine lokalen Shield-Listen. Adressen: [offizielle Anleitung](https://adguard-dns.io/en/public-dns.html). Ein vorhandener Pi-hole, AdGuard Home oder beliebiger eigener kompatibler Resolver bleibt unverändert; für Android Private DNS braucht man einen gültigen DoT-Hostnamen. Ein Pi-hole mit reinem Klartext-DNS kann weiter über das bestehende WLAN bzw. den Router genutzt werden.
