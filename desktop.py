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


def apply_app_icon(window):
    """Apply the original WHO ARE YOU? icon to any Tk window."""
    try:
        ico = engine.ROOT / 'assets' / 'icon.ico'
        png = engine.ROOT / 'assets' / 'who-are-you.png'
        if ico.is_file() and window.tk.call('tk', 'windowingsystem') == 'win32':
            window.iconbitmap(default=str(ico))
        elif png.is_file():
            img = tk.PhotoImage(file=str(png))
            window._app_icon = img
            window.iconphoto(True, img)
    except tk.TclError:
        pass


WELCOME_GUIDE = """Willkommen bei SCHRÖDINGER ABSURDUM!
Alles läuft lokal auf deinem Gerät. Nichts wird ohne deine Freigabe gesendet.

So nutzt du die App in 4 einfachen Schritten:

  0. Ersteinrichtung (Wizard)
     Startet einen kurzen, freiwilligen Assistenten für DNS-Schutz und Löschanfragen.

  1. PREVENTION — Tracking verhindern
     Klicke links auf „DNS & Schutz-Setup“, um deinen DNS zu prüfen oder einen
     eigenen Resolver (AdGuard, Pi-hole, DoT/DoH) unverbindlich vorzuschauen.

  2. OBFUSCATION — Profilbildung erschweren
     • „Personas erzeugen“: Zeigt fiktive Such- und Interessensprofile (48 Starter).
     • „Isolierter Browser“: Öffnet Chrome/Brave/Edge in einem eigenen Profil ohne
       deine echten Cookies oder Logins.
     • „Persona Studio“ & „Snapshot Manager“: Eigene Personas & Snapshots verwalten.

  3. & 4. ERASURE & ENFORCEMENT — Gespeicherte Daten löschen & Rechte durchsetzen
     Klicke auf „Data Rights Center öffnen“, um:
     • geprüfte europäische & internationale Datenbroker zu durchsuchen,
     • alle 7 DSGVO-Anträge (Auskunft, Löschung, Widerspruch, Beschwerde…) vorzubereiten,
     • Fristen (30/45 Tage) zu überwachen, Antworten lokal zu prüfen und
     • ein vollständiges Nachweis-ZIP für Beschwerden zu exportieren.
"""


class Desktop:
    def __init__(self, window):
        import os
        self.window = window
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.buttons = []
        window.title('SCHRÖDINGER ABSURDUM — WHO ARE YOU?')
        window.geometry('980x680')
        window.minsize(720, 520)
        window.configure(background=BG)
        window.protocol('WM_DELETE_WINDOW', self.close)
        apply_app_icon(window)

        header = tk.Frame(window, bg=BG)
        header.pack(fill='x', padx=22, pady=(16, 10))
        tk.Label(header, text='SCHRÖDINGER ABSURDUM', bg=BG, fg=ACCENT,
                 font=('TkDefaultFont', 20, 'bold')).pack(side='left')
        tk.Label(header, text='WHO ARE YOU? · PREVENT · OBFUSCATE · ERASE · ENFORCE', bg=BG, fg=TEXT,
                 font=('TkDefaultFont', 10)).pack(side='right', pady=(6, 0))

        body = tk.Frame(window, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 10))

        nav = tk.Frame(body, bg=BG, width=290)
        nav.pack(side='left', fill='y', padx=(0, 14))
        nav.pack_propagate(False)

        self._nav_section(nav, 'START · SCHRITT FÜR SCHRITT')
        self._nav_btn(nav, 'Ersteinrichtung (Wizard)', self.wizard)

        self._nav_section(nav, '1. PREVENTION (TRACKING STOPPEN)')
        self._nav_btn(nav, 'DNS & Schutz-Setup', self.privacy_center)

        self._nav_section(nav, '2. OBFUSCATION (PROFILE VERWISCHEN)')
        self._nav_action(nav, 'Personas erzeugen (48 Starter)', sample)
        self._nav_btn(nav, 'Isolierter Browser (ohne Cookies)', self.isolated_browser)
        self._nav_btn(nav, 'Persona Studio (bearbeiten)', self.studio)
        self._nav_btn(nav, 'Snapshot Manager', self.snapshots)

        self._nav_section(nav, '3. & 4. ERASURE & ENFORCEMENT')
        self._nav_btn(nav, 'Data Rights Center öffnen', self.data_rights_center)
        self._nav_action(nav, 'Schnell-Entwurf: DSGVO-Auskunft', lambda: data_rights.render('auskunft'))

        self._nav_section(nav, 'FORSCHUNG & SYSTEM')
        self._nav_action(nav, 'Privacy Lab starten', lambda: show_json(privacy_lab.run(42, 1000)))
        self._nav_btn(nav, 'Lokaler Betrieb & Status', self.runtime_panel)
        self._nav_btn(nav, 'Quellen & Datenbestand', self.sources)

        panel = tk.Frame(body, bg=PANEL)
        panel.pack(side='right', fill='both', expand=True)
        scrollbar = ttk.Scrollbar(panel)
        scrollbar.pack(side='right', fill='y')
        self.output = tk.Text(panel, wrap='word', bg=PANEL, fg=TEXT, padx=18, pady=16,
                              highlightthickness=0, borderwidth=0, yscrollcommand=scrollbar.set,
                              font=('TkDefaultFont', 11), state='normal')
        self.output.insert('1.0', WELCOME_GUIDE)
        self.output.configure(state='disabled')
        self.output.pack(fill='both', expand=True)
        scrollbar.configure(command=self.output.yview)

        self.status = tk.StringVar(value='Bereit — wähle links einen Schritt oder starte die Ersteinrichtung.')
        tk.Label(window, textvariable=self.status, bg=BG, fg=TEXT).pack(anchor='w', padx=22, pady=(0, 12))
        if not os.environ.get('SCHROEDINGER_NO_WIZARD'):
            try:
                import data_rights_center
                if not data_rights_center.load_wizard_config().get('completed'):
                    window.after(200, self.wizard)
            except Exception:
                pass

    def _nav_section(self, parent, title):
        tk.Label(parent, text=title, bg=BG, fg=ACCENT,
                 font=('TkDefaultFont', 9, 'bold')).pack(anchor='w', pady=(10, 3))

    def _nav_btn(self, parent, label, action):
        button = ttk.Button(parent, text=label, command=action)
        button.pack(fill='x', pady=2)
        self.buttons.append(button)
        return button

    def _nav_action(self, parent, label, action):
        return self._nav_btn(parent, label, lambda: self.run(action))

    def add_button(self, parent, label, action):
        button = ttk.Button(parent, text=label, command=action)
        button.pack(side='left', padx=2)
        self.buttons.append(button)
        return button

    def add_action(self, parent, label, action):
        return self.add_button(parent, label, lambda: self.run(action))

    def snapshots(self):
        from snapshot_ui import SnapshotPanel

        try:
            SnapshotPanel(self.window)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Persona Snapshot Manager', str(exc), parent=self.window)

    def privacy_center(self):
        from shield_ui import PrivacyCenter

        PrivacyCenter(self.window)

    def wizard(self):
        from wizard_ui import FirstRunWizard

        FirstRunWizard(self.window)

    def data_rights_center(self):
        from data_rights_ui import DataRightsCenterWindow

        DataRightsCenterWindow(self.window)

    def isolated_browser(self):
        import data_rights_center as center

        name = simpledialog.askstring(
            'Isolierter Browser',
            'Profilname (z.B. persona-1 oder dsgvo-portal):',
            initialvalue='persona-browser',
            parent=self.window,
        )
        if not name:
            return
        try:
            info = center.launch_isolated_browser_profile(name)
            self.status.set(f"Isolierter Browser ({info['browser']}) gestartet: {info['profile_dir']}")
        except Exception as exc:
            messagebox.showerror('Isolierter Browser', str(exc), parent=self.window)

    def runtime_panel(self):
        from runtime_control import LocalRuntime

        RuntimePanel(self.window, LocalRuntime(engine.ROOT, engine.DATA_ROOT))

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


class RuntimePanel:
    def __init__(self, parent, runtime):
        self.runtime = runtime
        self.window = tk.Toplevel(parent)
        self.window.title('Lokale Persona-Rotation')
        self.window.geometry('700x420')
        self.window.transient(parent)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.after = None
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        bar = ttk.Frame(self.window, padding=8)
        bar.pack(fill='x')
        for title, action in (('Start', 'start'), ('Pause', 'pause'), ('Fortsetzen', 'resume'),
                              ('Stop', 'stop'), ('Notstopp', 'kill'), ('Entsperren', 'reset-kill')):
            ttk.Button(bar, text=title, command=lambda a=action: self.command(a)).pack(side='left', padx=2)
        self.status = tk.StringVar(value='Status wird geladen …')
        ttk.Label(self.window, textvariable=self.status, padding=8).pack(anchor='w')
        ttk.Label(self.window, text='Alle Kandidaten bleiben lokal. Kein Browserstart, keine Netzwerkanfragen.').pack(anchor='w', padx=8)
        self.view = tk.Text(self.window, wrap='word', height=10, state='disabled')
        self.view.pack(fill='both', expand=True, padx=8, pady=8)
        self.refresh()

    def command(self, action):
        if self.job is not None and not self.job.done():
            if action != 'kill':
                return
            # A bounded generation transaction already in progress may complete;
            # the stop is persisted immediately afterwards before another tick.
        self.job = self.worker.submit(self.runtime.action, action)

    def sample(self):
        self.runtime.tick()
        return self.runtime.status()

    def refresh(self):
        if self.job is not None and self.job.done():
            try:
                report = self.job.result()
                self.status.set(f"{report['state']} · Zyklen {report['cycles']} · {report['active_persona'] or '—'}")
                self.view.configure(state='normal')
                self.view.delete('1.0', 'end')
                self.view.insert('1.0', show_json(report['candidates']))
                self.view.configure(state='disabled')
            except Exception as exc:
                self.status.set(f'Lokaler Vorgang fehlgeschlagen: {exc}')
            self.job = None
        if self.job is None:
            self.job = self.worker.submit(self.sample)
        self.after = self.window.after(1000, self.refresh)

    def close(self):
        if self.after is not None:
            self.window.after_cancel(self.after)
        self.worker.shutdown(wait=False)
        self.window.destroy()


def main():
    window = tk.Tk()
    Desktop(window)
    window.mainloop()


if __name__ == '__main__':
    main()
