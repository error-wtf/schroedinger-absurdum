"""Tk Privacy Center. It never escalates privileges or changes DNS on its own."""
import json
from queue import Empty, Queue
import shlex
from threading import Thread
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import shield
from platform_support import detect_platform
from shield_discovery import OBS_LIMIT, analyze
from shield_hosts import LIMIT, split_managed
from shield_setup import DNS_CHOICES, PROTOCOLS, detect_current_dns, dns_plan

HELPER = '/usr/lib/schroedinger/shield_hosts.py'


class PrivacyCenter:
    def __init__(self, parent):
        self.platform = detect_platform()['platform']
        self.window = tk.Toplevel(parent)
        self.window.title('SCHRÖDINGER PRIVACY CENTER')
        self.window.geometry('770x720')
        self.window.minsize(620, 560)
        self.window.transient(parent)
        self.path = None
        self.observed = None
        self.snapshot = tk.StringVar(value='Kein Kandidat gewählt')
        self.choice = tk.StringVar(value=DNS_CHOICES['keep'])
        self.protocol = tk.StringVar(value='dns')
        self.primary, self.secondary, self.endpoint = (tk.StringVar() for _ in range(3))
        tabs = ttk.Notebook(self.window)
        tabs.pack(fill='both', expand=True, padx=10, pady=10)
        protection, setup = ttk.Frame(tabs, padding=10), ttk.Frame(tabs, padding=10)
        tabs.add(protection, text='Privacy Shield')
        tabs.add(setup, text='DNS Setup')
        ttk.Label(protection, text='WHO ARE YOU? / ERROR.WTF', font=('TkDefaultFont', 16)).pack(anchor='w')
        ttk.Label(protection, textvariable=self.snapshot, wraplength=680).pack(anchor='w', pady=8)
        self._buttons(protection, ('Kandidat auswählen', self.pick), ('Status lesen', self.status),
                      ('Discovery-TSV öffnen', self.discover), ('DNS-Export', self.export_dns))
        self._buttons(protection, ('Hosts-Diff', self.diff),
                      ('Aktivierung vorbereiten', lambda: self.prepare(False)),
                      ('Deaktivierung vorbereiten', lambda: self.prepare(True)))
        self.output = self._text(protection, 16)
        ttk.Label(setup, text='Freie Wahl des DNS-Anbieters. Kein automatischer Wechsel.').pack(anchor='w', pady=8)
        ttk.Combobox(setup, state='readonly', textvariable=self.choice, values=tuple(DNS_CHOICES.values()),
                     width=65).pack(anchor='w', fill='x')
        form = ttk.Frame(setup)
        form.pack(fill='x', pady=8)
        for i, (label, var) in enumerate((('Protokoll', self.protocol), ('Primärer DNS', self.primary),
                                          ('Sekundärer DNS', self.secondary), ('DoT-Hostname / DoH-URL', self.endpoint))):
            ttk.Label(form, text=label).grid(column=0, row=i, sticky='w', padx=(0, 7), pady=2)
            if i == 0:
                ttk.Combobox(form, state='readonly', textvariable=var, values=PROTOCOLS).grid(column=1, row=i, sticky='ew')
            else:
                ttk.Entry(form, textvariable=var).grid(column=1, row=i, sticky='ew')
        form.columnconfigure(1, weight=1)
        self._buttons(setup, ('Konfiguration vorschauen', self.setup_plan),
                      ('Lokale DNS-Konfiguration lesen', lambda: self.setup_plan(detect=True)),
                      ('Entwurf kopieren', self.copy_setup))
        self.probe_button = ttk.Button(setup, text='Einzelnen DNS-Resolver testen…', command=self.test_resolver)
        self.probe_button.pack(anchor='w', pady=(4, 0))
        self.probe_pending = None
        self.window.bind('<Destroy>', self.cancel_probe_display, add=True)
        self.dns_output = self._text(setup, 12)
        self.status()
        self.setup_plan()

    @staticmethod
    def _buttons(parent, *items):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=4)
        for title, action in items:
            ttk.Button(row, text=title, command=action).pack(side='left', padx=(0, 4))

    @staticmethod
    def _text(parent, height):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True, pady=8)
        view = tk.Text(frame, height=height, wrap='word', state='disabled')
        scroll = ttk.Scrollbar(frame, command=view.yview)
        view.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        view.pack(fill='both', expand=True)
        return view

    @staticmethod
    def _put(view, text):
        view.configure(state='normal')
        view.delete('1.0', 'end')
        view.insert('1.0', text)
        view.configure(state='disabled')

    def _load(self):
        if self.path is None:
            raise ValueError('Zuerst einen lokalen Shield-Kandidaten wählen.')
        return shield.load_snapshot(self.path)

    def pick(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[('Shield JSON', '*.json')])
        if path:
            try:
                row = shield.load_snapshot(path)
            except (ValueError, OSError, RecursionError) as exc:
                self._put(self.output, str(exc))
                return
            self.path = Path(path).absolute()
            self.snapshot.set(f"Kandidat: {row['profile']} · {len(row['domains']):,} Regeln · {row['version'][:16]}…")
            self.observed = None
            self.status()

    def status(self):
        file = shield.hosts_for(self.platform)
        try:
            rules, profile = split_managed(shield.read_bounded(file, LIMIT))[2:] if file else (None, None)
            installed = f'{len(rules):,}' if rules is not None else '—'
            native = f'Hosts-Abschnitt: {installed} Einträge · Profil {profile or "—"}\n'
        except (ValueError, OSError):
            native = 'Hosts-Abschnitt: nicht lesbar oder Konflikt; keine Änderung.\n'
        status = native + (
            'Blockierte Telemetrie / Tracker / Werbung: — (kein Ereignissensor)\n'
            f'Unbekannte Endpunkte: {self.observed["unknown_domains"] if self.observed else "— (nicht erhoben)"}\n'
            'Netzwerkbeobachtung: nur freiwilliger, lokaler Import aggregierter Domainzählung.\n'
            'Aktive Persona und Rotation: im bestehenden Offline-Persona-Kern, kein dauerhafter Status hier.\n'
            'Externe Suche: kein automatischer Versand im Privacy Center.\n'
            'Profilwirkung: nur Ergebnisse aus Privacy Lab/Benchmark, kein Live-Privacy-Score.\n'
            'DSGVO: lokale Vorlagen im Hauptfenster, kein automatischer Versand.\n'
        )
        if self.path:
            try:
                row = self._load()
                status += (f"\nKandidaten-SHA-256: {row['version']}\nKompiliert: {row['compiled_at']}\n"
                           f"Exakte Ausnahmen im Kandidaten: {len(row['allow'])}\n")
                status += '\n'.join(f"{s.get('id')} · {s.get('category')} · {s.get('upstream_version') or 'lokal'}"
                                    for s in row['sources'])
            except (ValueError, OSError, RecursionError):
                status += '\nKandidat ist nicht mehr lesbar oder hat sich verändert.'
        self._put(self.output, status)

    def show_preview(self, remove=False):
        row = None if remove else self._load()
        result = shield.preview(row, remove=remove)
        lines = [f"Zieldatei: {result['hosts_file']}", f"Profil: {result['profile'] or 'deaktivieren'}",
                 f"+{len(result['added'])} / −{len(result['removed'])} / {len(result['shadowed'])} fremde Einträge geschützt",
                 f"Freigabedigest: {result['approval']}", 'Ausschnitt (vollständige Vorschau: shield.py preview):']
        lines.extend(sign + d for key, sign in (('added', '+ '), ('removed', '− ')) for d in result[key][:35])
        self._put(self.output, '\n'.join(lines))
        return result

    def diff(self):
        try:
            self.show_preview()
        except (ValueError, OSError, RecursionError) as exc:
            self._put(self.output, str(exc))

    def prepare(self, remove):
        try:
            result = self.show_preview(remove=remove)
            if self.platform != 'linux' or not Path(HELPER).is_file():
                self.output.configure(state='normal')
                self.output.insert('end', '\n\nNur Vorschau: kein installierter Linux-Admin-Helper erkannt.')
                self.output.configure(state='disabled')
                return
            if not messagebox.askyesno('Systemänderung vorbereiten',
                    'Ziel /etc/hosts; nur der markierte Abschnitt, mit privatem Backup und Rollback. '
                    'Anwendungen können beeinträchtigt werden, Nulladressen können lokale Dienste erreichen. '
                    'DNS und VPN bleiben unverändert. Berechtigungen erst in deinem Terminal. '
                    'Befehl mit Freigabedigest anzeigen?', parent=self.window, default='no'):
                return
            command = 'sudo /usr/bin/python3 -I ' + HELPER
            if remove:
                command += ' remove --approve ' + result['approval']
            else:
                options = ' --accept-sinkhole-risk'
                if result['profile'] == 'aggressive':
                    if not messagebox.askyesno('Aggressives Profil', 'Zusätzliches Risiko von Fehlblockaden akzeptieren?',
                                               parent=self.window, default='no'):
                        return
                    options += ' --accept-aggressive'
                command = ('python3 ' + shlex.quote(str(Path(shield.__file__))) + ' request '
                           + shlex.quote(str(self.path)) + ' | ' + command + ' apply --approve '
                           + result['approval'] + options)
            self._put(self.output, 'Vorschau bestätigt. Nichts geändert. Prüfe den Befehl und führe ihn bei Bedarf selbst aus.\n'
                      'Verwende nur einen aus vertrauenswürdiger Quelle installierten Helper.\n\n' + command)
        except (ValueError, OSError, RecursionError) as exc:
            self._put(self.output, str(exc))

    def export_dns(self):
        try:
            content = shield.dnsmasq_export(self._load())
            path = filedialog.asksaveasfilename(parent=self.window, defaultextension='.conf')
            if path:
                with Path(path).open('x', encoding='ascii', newline='\n') as stream:
                    stream.write(content)
                self._put(self.output, 'Lokale dnsmasq-Datei erzeugt. Enthält Subdomain-Regeln. '
                          'Vor Import prüfen. Kein Resolver wurde verändert oder gestartet.')
        except (ValueError, OSError, RecursionError) as exc:
            self._put(self.output, str(exc))

    def discover(self):
        path = filedialog.askopenfilename(parent=self.window, filetypes=[('Aggregierte Domainzahlen', '*.tsv')])
        if path:
            try:
                self.observed = analyze(shield.read_bounded(path, OBS_LIMIT), self._load() if self.path else None)
                self.status()
            except (ValueError, OSError, RecursionError) as exc:
                self._put(self.output, str(exc))

    def setup_plan(self, detect=False):
        try:
            choice = next(key for key, label in DNS_CHOICES.items() if label == self.choice.get())
            fields = (self.primary.get(), self.secondary.get(), self.endpoint.get()) if choice == 'custom' else ('', '', '')
            row = dns_plan(self.platform, choice, self.protocol.get(), *fields)
            if detect:
                row['observed_dns'] = detect_current_dns(self.platform)
            self._put(self.dns_output, json.dumps(row, ensure_ascii=False, indent=2))
            return row
        except (ValueError, StopIteration) as exc:
            self._put(self.dns_output, str(exc))
            return None

    def copy_setup(self):
        row = self.setup_plan()
        if row is not None:
            self.window.clipboard_clear()
            self.window.clipboard_append(json.dumps(row, ensure_ascii=False, indent=2))

    def cancel_probe_display(self, event):
        if event.widget == self.window and self.probe_pending is not None:
            self.window.after_cancel(self.probe_pending)
            self.probe_pending = None

    def test_resolver(self):
        from dns_probe import QUERY_NAME, probe_plan, probe_target

        plan = self.setup_plan()
        if plan is None:
            return
        addresses = plan['servers']
        if not addresses:
            self._put(self.dns_output, 'Kein Test: Wähle einen Resolver mit einer expliziten IP. '
                      'Bei DoT/DoH bleibt die Vorschau ohne IP weiterhin möglich.')
            return
        index = 1
        if len(addresses) > 1:
            index = simpledialog.askinteger('Resolver für diesen Test wählen',
                '\n'.join(f'{i}. {ip}' for i, ip in enumerate(addresses, 1)), parent=self.window,
                minvalue=1, maxvalue=len(addresses), initialvalue=1)
            if index is None:
                return
        try:
            address, transport, endpoint, port = probe_target(plan, addresses[index - 1])
        except ValueError as exc:
            self._put(self.dns_output, str(exc))
            return
        if not messagebox.askyesno('Eine DNS-Anfrage freigeben?',
                f'Ziel-IP: {address}\nPort: {port} · {transport}\n'
                + (f'TLS-Ziel: {endpoint}\n' if endpoint else 'Unverschlüsselter DNS-Test.\n')
                + f'Testname: {QUERY_NAME}\n\nDer ausgewählte Resolver erhält die Anfrage und deine IP. '
                'Keine Ersatzserver und keine Änderung am System. Ein Test belegt keine Filterwirkung.',
                parent=self.window, default='no'):
            return
        self.probe_button.state(['disabled'])
        self._put(self.dns_output, 'Warte auf den ausdrücklich freigegebenen DNS-Test…')
        pending = Queue(maxsize=1)

        def run():
            try:
                result = probe_plan(plan, address, approved=True)
                pending.put(json.dumps(result, ensure_ascii=False, indent=2))
            except (ValueError, OSError) as exc:
                pending.put(f'DNS-Test fehlgeschlagen: {exc}')
            except Exception as exc:
                # Always return to the UI; do not print raw network/loader exceptions.
                pending.put(f'DNS-Test fehlgeschlagen ({type(exc).__name__}).')

        def display():
            self.probe_pending = None
            try:
                output = pending.get_nowait()
            except Empty:
                self.probe_pending = self.window.after(80, display)
                return
            self._put(self.dns_output, output)
            self.probe_button.state(['!disabled'])

        Thread(target=run, daemon=True).start()
        self.probe_pending = self.window.after(80, display)
