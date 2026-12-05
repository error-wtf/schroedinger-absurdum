# Selbst hosten

Nutze ausschließlich den geprüften öffentlichen Quellbaum. Der Python-
Installer kopiert ihn in ein neues Verzeichnis und startet keinen Dienst.
`--install-sdk` installiert die SDK-Abhängigkeiten in eine virtuelle
Umgebung. Für Offline-Installationen stelle diese Pakete lokal bereit.

```sh
sh self-hosting/install.sh ./persona-server --install-sdk
cd persona-server
./.venv/bin/python persona_mcp.py --transport stdio
# Oder explizit nur auf Loopback lauschen:
./.venv/bin/python persona_mcp.py --transport streamable-http
```

Unter Windows gibt es `self-hosting/install.ps1` und
`.venv/Scripts/python.exe`. Eine stdio-Beispielkonfiguration liegt unter
`self-hosting/stdio.json`. Der Container startet ohne KI mit schreibgeschütztem
Dateisystem und veröffentlicht seinen Port standardmäßig nur lokal.
`docker compose up --build` richtet diesen lokalen Container ein.

Für einen VPS setze TLS, den exakten Host und eine bewusst gewählte
Origin-Allowlist hinter einem Reverse Proxy. Die nginx-Vorlage begrenzt
Aufrufrate und Body-Größe, deaktiviert Access-Logs und kann signierte
Snapshot-Dateien statisch bereitstellen. Konfiguriere beim MCP passend
`--host schroedinger.piduncu.com` und nur bei Bedarf exakte `--origin`-Werte.
Die Vorlagen enthalten keine Zugangsdaten. Vor einer produktiven Freigabe
sind DNS, bestehende Dienste, Zertifikate, Backups, Firewall und Ressourcen
zu prüfen. Der Server darf keine privaten Dienste oder Verwaltungsdaten
als Mounts oder Umgebungsvariablen erhalten.

`self-hosting/backup.py QUELLE NEUES_ZIEL` kopiert eine gestoppte öffentliche
Bibliothek ohne virtuelle Umgebung oder administrative Daten. Für den Restore
verwende `python self-hosting/backup.py BACKUP NEUES_ZIEL --restore`; dabei
werden die Dateihashes vor dem Bereitstellen des Zielverzeichnisses geprüft.
`self-hosting/uninstall.py` markiert die Installation
als außer Betrieb und behält die Daten. Benutzer-Units werden vom
Betreiber separat aktiviert und gestoppt.

Die optionale lokale Modellpflege erzeugt geprüfte **Entwürfe**:
`python weekly_worker.py generate --limit 1`. Der Worker verwendet das
installierte Modell `gemma4:12b` per Loopback und lädt kein Modell herunter.
Die Linux-Beispiel-Units können einen Wochenlauf starten. Auf Desktop-
Plattformen sind Zeitplanung und Supervisor optional. Es gibt keinen
administrativen Rückkanal aus dem MCP. Ein Supervisor kann JSON-Reports
lesen und den nächsten Herausgeberentscheid vorbereiten.
