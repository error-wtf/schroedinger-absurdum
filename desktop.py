"""Desktop presentation of the shared Python snapshot and privacy lab."""
from concurrent.futures import ThreadPoolExecutor
import json
import tkinter as tk
from tkinter import simpledialog, ttk

import data_rights
import engine
import privacy_lab
import persona_sources
from snapshot_updates import active_snapshot

BG = '#191e1b'
PANEL = '#252d27'
TEXT = '#e5e8df'
ACCENT = '#dbf0b2'


def sample():
    snapshot = active_snapshot(engine.DATA_ROOT / '.snapshots')
    rows = engine.sample_local(engine.ROOT, engine.DATA_ROOT, 8, snapshot=snapshot)
    return '\n\n'.join(f"{row['persona']}\n{row['query']}" for row in rows)


class Desktop:
    def __init__(self, window):
        self.window = window
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.buttons = []
        window.title('SCHRÖDINGER ABSURDUM')
        window.geometry('790x580')
        window.minsize(520, 400)
        window.configure(background=BG)
        window.protocol('WM_DELETE_WINDOW', self.close)

        tk.Label(window, text='SCHRÖDINGER ABSURDUM', bg=BG, fg=ACCENT,
                 font=('TkDefaultFont', 23, 'bold')).pack(anchor='w', padx=26, pady=(23, 12))
        actions = tk.Frame(window, bg=BG)
        actions.pack(fill='x', padx=24, pady=(0, 15))
        self.add_action(actions, 'Personas erzeugen', sample)
        self.add_action(actions, 'Privacy Lab starten',
                        lambda: json.dumps(privacy_lab.run(42, 1000), ensure_ascii=False, indent=2))
        self.add_action(actions, 'DSGVO-Auskunft', lambda: data_rights.render('auskunft'))
        tk.Button(actions, text='Persona Studio', command=self.studio).pack(side='left', padx=2)
        tk.Button(actions, text='Quellen', command=self.sources).pack(side='left', padx=2)

        output_panel = tk.Frame(window, bg=PANEL)
        output_panel.pack(fill='both', expand=True, padx=26, pady=(0, 14))
        scrollbar = ttk.Scrollbar(output_panel)
        scrollbar.pack(side='right', fill='y')
        self.output = tk.Text(output_panel, wrap='word', bg=PANEL, fg=TEXT, padx=16, pady=14,
                              highlightthickness=0, borderwidth=0, yscrollcommand=scrollbar.set,
                              font=('TkDefaultFont', 12), state='disabled')
        self.output.pack(fill='both', expand=True)
        scrollbar.configure(command=self.output.yview)
        self.status = tk.StringVar(value='')
        tk.Label(window, textvariable=self.status, bg=BG, fg=TEXT).pack(anchor='w', padx=26, pady=(0, 12))

    def studio(self):
        values = []
        for label in ('Persona-ID', 'Kurze fiktive Biografie', 'Kurze fiktive Story', 'Lokales Suchfragment'):
            value = simpledialog.askstring('Persona Studio', label, parent=self.window)
            if value is None:
                return
            values.append(value)
        def save():
            folder = persona_sources.studio(engine.DATA_ROOT, *values)
            from contextlib import closing
            import sqlite3

            active = active_snapshot(engine.DATA_ROOT / '.snapshots')
            with closing(sqlite3.connect((active or engine.DATA_ROOT) / 'index.sqlite3', timeout=30)) as db:
                engine.index(db, engine.deny_words(), (active or engine.ROOT) / 'personas',
                             engine.DATA_ROOT / 'custom_personas')
            return f'Persona {folder.name} gespeichert und indexiert.'
        self.run(save)

    def sources(self):
        url = simpledialog.askstring('Persona Sources',
                                     'HTTPS-MCP-URL hinzufügen. Leer lassen, um die Liste zu sehen.',
                                     parent=self.window)
        if url is None:
            return
        if not url.strip():
            self.run(lambda: json.dumps(persona_sources.registry(engine.DATA_ROOT), indent=2, ensure_ascii=False))
            return
        name = simpledialog.askstring('Persona Sources', 'Name der Quelle', parent=self.window)
        if name is not None:
            self.run(lambda: json.dumps(persona_sources.registry(engine.DATA_ROOT, name, url.strip()),
                                        indent=2, ensure_ascii=False))

    def add_action(self, parent, label, action):
        button = ttk.Button(parent, text=label, command=lambda: self.run(action))
        button.pack(side='left', padx=2)
        self.buttons.append(button)

    def run(self, action):
        for button in self.buttons:
            button.configure(state='disabled')
        self.status.set('Lokale Verarbeitung …')
        self.job = self.executor.submit(action)
        self.window.after(80, self.check_job)

    def check_job(self):
        if not self.job.done():
            self.window.after(80, self.check_job)
            return
        try:
            text = self.job.result()
            self.status.set('Fertig')
        except Exception as error:
            text = str(error)
            self.status.set('Vorgang fehlgeschlagen')
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('1.0', text)
        self.output.configure(state='disabled')
        for button in self.buttons:
            button.configure(state='normal')

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.window.destroy()


def main():
    window = tk.Tk()
    Desktop(window)
    window.mainloop()


if __name__ == '__main__':
    main()
