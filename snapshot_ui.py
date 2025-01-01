"""Tk interface for the real local snapshot manager."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import engine
import persona_sources
import snapshot_manager as manager
from snapshot_catalog import OFFICIAL_MCP


class SnapshotPanel:
    def __init__(self, parent, root=engine.DATA_ROOT):
        self.root = root
        self.window = tk.Toplevel(parent)
        self.window.title('Persona Snapshot Manager')
        self.window.geometry('1090x665')
        self.window.minsize(630, 520)
        self.window.transient(parent)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.after = None
        self.controls = []
        self.selected = tk.StringVar(value=manager.OFFICIAL)
        self.version = tk.StringVar()
        self.local = tk.StringVar()
        self.download = tk.StringVar()
        self.slot = tk.StringVar(value='eigene-bibliothek')
        self.local_version = tk.StringVar(value='1.0.0')
        self.status = tk.StringVar(value='Noch keine Netzwerkanfrage. Quellen sind optional.')
        self.offline = tk.BooleanVar(value=manager.network_offline(root))
        self.official = tk.BooleanVar(value=False)
        self.source_name = tk.StringVar()
        self.source_url = tk.StringVar()

        self.sources_rows = {}
        self.local_rows = {}
        frame = ttk.Frame(self.window, padding=10)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Persona Snapshot Manager', font=('TkDefaultFont', 15, 'bold')).pack(anchor='w')
        ttk.Label(frame, text=f'Offizieller ERROR.WTF MCP (optional): {OFFICIAL_MCP}').pack(anchor='w', pady=4)
        bar = ttk.Frame(frame)
        bar.pack(fill='x', pady=2)
        self.check(bar, 'Offiziellen MCP aktivieren', self.official, self.toggle_official)
        self.check(bar, 'Vollständiger Offline-Modus (App)', self.offline, self.toggle_offline)

        box = ttk.LabelFrame(frame, text='Quelle wählen / hinzufügen', padding=5)
        box.pack(fill='x', pady=4)
        row = ttk.Frame(box); row.pack(fill='x')
        ttk.Label(row, text='Ausgewählter MCP').pack(side='left')
        self.source_box = ttk.Combobox(row, textvariable=self.selected, state='readonly', width=25)
        self.source_box.pack(side='left', padx=4)
        self.label = ttk.Label(row)
        self.label.pack(side='left', padx=2)
        self.source_box.bind('<<ComboboxSelected>>', self.change_source)
        row = ttk.Frame(box); row.pack(fill='x', pady=3)
        self.entry(row, self.source_name, 18)
        self.entry(row, self.source_url, 42)
        self.button(row, 'Eigenen MCP hinzufügen', lambda: self.add_source(False))
        self.button(row, 'Community-MCP hinzufügen', lambda: self.add_source(True))

        box = ttk.LabelFrame(frame, text='Verfügbare Snapshots / Download', padding=5)
        box.pack(fill='x', pady=4)
        row = ttk.Frame(box); row.pack(fill='x')
        self.button(row, 'Verbindung testen', lambda: self.remote(manager.test_source))
        self.button(row, 'Snapshots / Neueste Version', self.list_remote)
        ttk.Label(row, text='Version').pack(side='left', padx=(6, 0))
        self.version_box = ttk.Combobox(row, textvariable=self.version, width=13)
        self.version_box.pack(side='left', padx=4)
        self.button(row, 'Vorschau', lambda: self.remote(manager.preview, self.version.get().strip()))
        self.button(row, 'Herunterladen', self.download_remote)
        row = ttk.Frame(box); row.pack(fill='x', pady=3)
        ttk.Label(row, text='Download-ID').pack(side='left')
        self.download_box = ttk.Combobox(row, textvariable=self.download, width=34)
        self.download_box.pack(side='left', padx=4)
        self.button(row, 'Integrität überprüfen', lambda: self.local_call(manager.verify_download, self.download.get().strip()))
        self.button(row, 'Installieren', lambda: self.local_call(manager.install_download, self.download.get().strip()))
        self.button(row, 'Downloads anzeigen', self.refresh)

        box = ttk.LabelFrame(frame, text='Lokale Bibliotheken: Installation ändert die Auswahl nicht', padding=5)
        box.pack(fill='x', pady=4)
        row = ttk.Frame(box); row.pack(fill='x')
        self.local_box = ttk.Combobox(row, textvariable=self.local, state='readonly', width=31)
        self.local_box.pack(side='left', padx=4)
        self.button(row, 'Aktivieren / ersetzen', lambda: self.activate('replace'))
        self.button(row, 'Zusammenführen', lambda: self.activate('merge'))
        self.button(row, 'Vorige Auswahl / Rollback', lambda: self.local_call(manager.rollback))
        self.button(row, 'Backup', self.backup)
        row = ttk.Frame(box); row.pack(fill='x', pady=3)
        ttk.Label(row, text='Bibliothek / Version').pack(side='left')
        self.entry(row, self.slot, 19); self.entry(row, self.local_version, 10)
        self.button(row, 'ZIP importieren', lambda: self.import_local(False))
        self.button(row, 'Ordner importieren', lambda: self.import_local(True))
        self.button(row, 'Eigene Personas exportieren', self.export)

        self.view = tk.Text(frame, wrap='word', height=10, state='disabled')
        self.view.pack(fill='both', expand=True, pady=4)
        ttk.Label(frame, textvariable=self.status).pack(anchor='w')
        self.refresh()

    def entry(self, parent, variable, width):
        ttk.Entry(parent, textvariable=variable, width=width).pack(side='left', padx=3)

    def button(self, parent, text, action):
        widget = ttk.Button(parent, text=text, command=action)
        widget.pack(side='left', padx=2)
        self.controls.append(widget)

    def check(self, parent, text, variable, action):
        widget = ttk.Checkbutton(parent, text=text, variable=variable, command=action)
        widget.pack(side='left', padx=2)
        self.controls.append(widget)

    def refresh(self):
        try:
            self.sources_rows = {r['name']: r for r in manager.sources(self.root)}
            self.official.set(self.sources_rows[manager.OFFICIAL]['enabled'])
            self.source_box['values'] = tuple(self.sources_rows)
            if self.selected.get() not in self.sources_rows:
                self.selected.set(manager.OFFICIAL)
            old = self.local.get()
            self.local_rows = {f"{'✓' if r['active'] else '–'} {r['slot']} {r['version']} · {r['id'][:7]}": r['id']
                               for r in manager.installed(self.root)}
            self.local_box['values'] = tuple(self.local_rows)
            if old not in self.local_rows:
                self.local.set(next(iter(self.local_rows), ''))
            self.download_box['values'] = tuple(x['id'] for x in manager.list_downloads(self.root))
            self.show_source()
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))

    def show_source(self):
        source = self.sources_rows.get(self.selected.get())
        self.label.configure(text='' if not source else source['location'] + (' · aktiv' if source['enabled'] else ' · aus'))

    def change_source(self, _event):
        self.version.set('')
        self.version_box['values'] = ()
        self.show_source()

    def toggle_official(self):
        try:
            manager.configure(self.root, manager.OFFICIAL, enabled=self.official.get())
            self.refresh()
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))

    def toggle_offline(self):
        try:
            self.offline.set(manager.set_network_offline(self.root, self.offline.get()))
            self.status.set('Offline: neue App-Netzwerkanfragen gesperrt.' if self.offline.get() else
                            'Offline-Sperre aufgehoben; es wurde keine Anfrage gestartet.')
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))

    def add_source(self, community):
        try:
            row = manager.configure(self.root, self.source_name.get().strip(), self.source_url.get().strip(), community=community)
            self.selected.set(row['name'])
            self.refresh()
            self.status.set('Quelle lokal gespeichert. Keine Netzwerkanfrage.')
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))

    def list_remote(self):
        def result(data):
            self.version_box['values'] = tuple(row['version'] for row in data['items'])
            self.version.set(data.get('latest') or '')
        self.remote(manager.remote_versions, callback=result)

    def download_remote(self):
        self.remote(manager.download, self.version.get().strip(), callback=lambda r: self.download.set(r['download']))

    def activate(self, mode):
        identifier = self.local_rows.get(self.local.get())
        if identifier:
            self.local_call(manager.activate, identifier, mode)
        else:
            self.status.set('Wähle eine installierte Bibliothek.')

    def import_local(self, directory):
        name = (filedialog.askdirectory(parent=self.window) if directory else
                filedialog.askopenfilename(parent=self.window, filetypes=[('Snapshot ZIP', '*.zip')]))
        if name:
            self.local_call(manager.import_local, Path(name), self.slot.get().strip(), self.local_version.get().strip())

    def backup(self):
        name = filedialog.asksaveasfilename(parent=self.window, defaultextension='.zip', filetypes=[('ZIP', '*.zip')])
        if name:
            self.local_call(manager.backup, Path(name))

    def export(self):
        name = filedialog.asksaveasfilename(parent=self.window, defaultextension='.zip', filetypes=[('ZIP', '*.zip')])
        if name:
            self.local_call(persona_sources.export, Path(name))

    def remote(self, function, *args, callback=None):
        source = self.selected.get()
        if self.offline.get() or not self.sources_rows.get(source, {}).get('enabled'):
            self.status.set('Offline oder Quelle ausgeschaltet. Keine Netzwerkanfrage.')
            return
        self.local_call(function, source, *args, callback=callback)

    def local_call(self, function, *args, callback=None):
        if self.job is not None:
            return
        for control in self.controls:
            control.configure(state='disabled')
        self.status.set('Vorgang läuft …')
        self.job = self.worker.submit(function, self.root, *args)
        self.after = self.window.after(80, self.result, callback)

    def result(self, callback):
        job = self.job
        if job is None:
            return
        if not job.done():
            self.after = self.window.after(80, self.result, callback)
            return
        try:
            result = job.result()
            if callback:
                callback(result)
            text = json.dumps(result, indent=2, ensure_ascii=False)
            self.status.set('Vorgang abgeschlossen.')
        except Exception as exc:
            text = str(exc)
            self.status.set('Vorgang verweigert oder fehlgeschlagen.')
        self.job = None
        self.after = None
        self.view.configure(state='normal')
        self.view.delete('1.0', 'end')
        self.view.insert('1.0', text)
        self.view.configure(state='disabled')
        for control in self.controls:
            control.configure(state='normal')
        self.refresh()

    def close(self):
        if self.job is not None:
            messagebox.showinfo('Persona Snapshot Manager', 'Ein laufender Vorgang muss zuerst enden.', parent=self.window)
            return
        if self.after is not None:
            self.window.after_cancel(self.after)
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.window.destroy()
