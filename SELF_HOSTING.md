# Selbst hosten

Python 3.10+; keine ERROR.WTF-Infrastruktur, kein Konto, keine Schlüssel oder KI erforderlich. Der Installer kopiert einen allowlist-basierten Baum und startet keinen Dienst. Mit `--install-sdk` installiert er gehashte, fest gepinnte Python-Pakete in eine neue virtuelle Umgebung. `--wheelhouse` erlaubt die Installation ohne Paketserver; dann passende Wheels vorab beschaffen. `--init-catalog` erzeugt die öffentliche Beispielbibliothek lokal (unsigniert; der offizielle Signierschlüssel ist nicht enthalten).

```sh
sh self-hosting/install.sh ./persona-server --install-sdk --init-catalog
cd persona-server
./.venv/bin/python -B persona_mcp.py --transport streamable-http --catalog-dir catalog
```

Windows: `self-hosting/install.ps1` und `.venv/Scripts/python.exe` verwenden. `--transport stdio` startet denselben Server ohne Netzwerk-Listener; `self-hosting/stdio.json` enthält ein Beispiel. `docker compose up --build` baut den isolierten Read-only-Container mit denselben Beispieldaten. Der Host-Port bleibt standardmäßig auf Loopback. Den fremden Container nicht in ein Netz privater KI-/Datenbankdienste aufnehmen; keine Secrets, Docker-Sockets, Home-Verzeichnisse oder persönlichen Bibliotheken mounten. Compose kann unter `./catalog` einen geprüften eigenen Lesekatalog schreibgeschützt mounten (siehe Kommentar in `compose.yaml`).

Für externe Nutzung: eigener Hostname, exakte `--host`- und gegebenenfalls `--origin`-Werte; TLS und Anforderungen an Ressourcenlimits über den bestehenden Reverse-Proxy. Die Vorlage in `self-hosting/nginx.conf` ist neutral. Gebe nur `/mcp` und `/snapshots/` frei, nicht den Backend-Port. Keine Origin-Wildcards, keine persönlichen Zugriffshistorien. Die eigene MCP-Adresse kann in der App ohne offiziellen Fallback gespeichert werden.

Mit `packaging/persona_package.py --source … --version …` eine neue Datenedition in einem frischen Versionsverzeichnis bauen. Der Server erwartet eine `catalog.json` mit `schema`, `latest` und `versions` (Versionsnummer → `starter`, `full` oder `community`). Die Verzeichnisse enthalten ZIP, Manifest, `LICENSE`, `personas/` und gegebenenfalls Signatur und öffentlichen Schlüssel. `--catalog-key` erzwingt die verifizierte Anbieteridentität beim Start. Server-ID und Dateneditionen bleiben von der Software getrennt.

Für Veröffentlichung ausschließlich über einen privaten, getrennten Prozess signieren. Alle Dateien vor Aktivierung kryptografisch nachprüfen; unveränderlichen Datenbaum in einem Zug umschalten und den Lesedienst neu laden. Vorherigen Baum für Rollback behalten. Betreiber können `self-hosting/backup.py` für eine Sicherung und einen Restore in ein neues Verzeichnis nutzen. Eine Inhaltsänderung erfordert eine neue Snapshot-Version.
