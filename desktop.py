"""Desktop presentation of the shared Python snapshot and privacy lab."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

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


def show_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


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
        self.add_action(actions, 'Privacy Lab starten', lambda: show_json(privacy_lab.run(42, 1000)))
        self.add_action(actions, 'DSGVO-Auskunft', lambda: data_rights.render('auskunft'))
        for name, run in (('Persona Studio', self.studio), ('Quellen', self.sources)):
            self.add_button(actions, name, run)
        panel = tk.Frame(window, bg=PANEL)
        panel.pack(fill='both', expand=True, padx=26, pady=(0, 14))
        scrollbar = ttk.Scrollbar(panel)
        scrollbar.pack(side='right', fill='y')
        self.output = tk.Text(panel, wrap='word', bg=PANEL, fg=TEXT, padx=16, pady=14,
                              highlightthickness=0, borderwidth=0, yscrollcommand=scrollbar.set,
                              font=('TkDefaultFont', 12), state='disabled')
        self.output.pack(fill='both', expand=True)
        scrollbar.configure(command=self.output.yview)
        self.status = tk.StringVar(value='')
        tk.Label(window, textvariable=self.status, bg=BG, fg=TEXT).pack(anchor='w', padx=26, pady=(0, 12))

    def add_button(self, parent, label, action):
        button = ttk.Button(parent, text=label, command=action)
        button.pack(side='left', padx=2)
        self.buttons.append(button)
        return button

    def add_action(self, parent, label, action):
        return self.add_button(parent, label, lambda: self.run(action))

    def edit_persona(self, *, replace=False):
        options = {'parent': self.window}
        name = simpledialog.askstring('Persona Studio', 'Persona-ID', **options)
        if not name:
            return
        values = []
        if replace:
            try:
                previous = persona_sources.read_studio(engine.DATA_ROOT, name)
            except (OSError, ValueError) as error:
                messagebox.showerror('Persona Studio', str(error), parent=self.window)
                return
        else:
            previous = ('', '', '')
        for label, initial in zip(('Fiktive Biografie', 'Fiktive Story', 'Lokales Suchfragment'), previous):
            value = simpledialog.askstring('Persona Studio', label, initialvalue=initial, **options)
            if value is None:
                return
            values.append(value)
        def save():
            result = persona_sources.studio(engine.DATA_ROOT, name, *values, replace=replace)
            visible = engine.catalog_ids(engine.ROOT, engine.DATA_ROOT,
                                         snapshot=active_snapshot(engine.DATA_ROOT / '.snapshots'))
            if result.name not in visible:
                raise ValueError('Persona wurde gespeichert, konnte aber nicht indexiert werden.')
            return f'Persona {result.name} gespeichert und indexiert.'
        self.run(save)

    def studio(self):
        dlg = tk.Toplevel(self.window)
        dlg.title('Persona Studio')
        def choose(action):
            dlg.destroy()
            action()
        for name, action in (('Erstellen', self.edit_persona), ('Bearbeiten', lambda: self.edit_persona(replace=True)),
                             ('ZIP exportieren', self.export_personas), ('ZIP importieren', self.import_personas)):
            ttk.Button(dlg, text=name, command=lambda f=action: choose(f)).pack(fill='x', padx=14, pady=3)
        dlg.transient(self.window)
        dlg.grab_set()

    def export_personas(self):
        name = filedialog.asksaveasfilename(parent=self.window, defaultextension='.zip', filetypes=[('ZIP', '*.zip')])
        if name:
            self.run(lambda: show_json(persona_sources.export(engine.DATA_ROOT, Path(name))))

    def import_personas(self):
        name = filedialog.askopenfilename(parent=self.window, filetypes=[('ZIP', '*.zip')])
        if name:
            def apply():
                imported = persona_sources.import_archive(engine.DATA_ROOT, Path(name))
                ids = engine.catalog_ids(engine.ROOT, engine.DATA_ROOT,
                                        snapshot=active_snapshot(engine.DATA_ROOT / '.snapshots'))
                return show_json({'imported': imported, 'index_visible': [i for i in imported if i in ids]})
            self.run(apply)

    def sources(self):
        dlg = tk.Toplevel(self.window)
        dlg.title('Persona-Quellen')
        try:
            entries = persona_sources.registry(engine.DATA_ROOT)
        except Exception as error:
            dlg.destroy()
            messagebox.showerror('Quellen', str(error), parent=self.window)
            return
        rows = tk.Listbox(dlg, width=70, height=8)
        rows.pack(fill='x', padx=12, pady=8)
        for row in entries:
            rows.insert('end', f"{row['name']} · Priorität {row['priority']} · "
                        f"{'aktiv' if row['enabled'] else 'aus'} · {'Cache' if row['cache_revision'] else 'ohne Cache'}")
        values = {name: tk.StringVar(dlg, initial) for name, initial in (('Name', ''), ('MCP-URL', ''), ('Priorität', '50'))}
        enabled = tk.BooleanVar(dlg, True)
        for label, var in values.items():
            ttk.Label(dlg, text=label).pack(anchor='w', padx=12)
            ttk.Entry(dlg, textvariable=var, width=66).pack(fill='x', padx=12)
        ttk.Checkbutton(dlg, text='Aktive Quelle', variable=enabled).pack(anchor='w', padx=12)
        def select(_):
            if not rows.curselection():
                return
            row = entries[rows.curselection()[0]]
            for label, key in zip(values, ('name', 'location', 'priority')):
                values[label].set(row[key])
            enabled.set(row['enabled'])
        rows.bind('<<ListboxSelect>>', select)
        def apply(fetch):
            data = [v.get().strip() for v in values.values()]
            on = enabled.get()
            if fetch and (not on or not messagebox.askyesno('Quelle aktualisieren',
                    'Einmalig vom angezeigten MCP-Endpunkt lesen und den lokalen Cache austauschen?', parent=dlg)):
                return
            dlg.destroy()
            def update():
                result = persona_sources.registry(engine.DATA_ROOT, data[0], data[1], int(data[2]), on)
                if fetch:
                    result = persona_sources.refresh(engine.DATA_ROOT, data[0])
                engine.catalog_ids(engine.ROOT, engine.DATA_ROOT,
                                   snapshot=active_snapshot(engine.DATA_ROOT / '.snapshots'))
                return show_json(result)
            self.run(update)
        ttk.Button(dlg, text='Speichern (offline)', command=lambda: apply(False)).pack(fill='x', padx=12, pady=3)
        ttk.Button(dlg, text='Speichern und Cache aktualisieren', command=lambda: apply(True)).pack(fill='x', padx=12, pady=3)
        dlg.transient(self.window)
        dlg.grab_set()

    def run(self, action):
        if self.job is not None:
            return
        for button in self.buttons:
            button.configure(state='disabled')
        self.status.set('Lokale Verarbeitung …')
        self.job = self.executor.submit(action)
        self.window.after(80, self.check_job)

    def check_job(self):
        if self.job is None:
            return
        if not self.job.done():
            self.window.after(80, self.check_job)
            return
        try:
            text = self.job.result()
            self.status.set('Fertig')
        except Exception as error:
            text = str(error)
            self.status.set('Vorgang fehlgeschlagen')
        finally:
            self.job = None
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
