"""Tkinter Data Rights Center (ERASURE & ENFORCEMENT) for SCHRÖDINGER ABSURDUM."""
from __future__ import annotations

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import data_rights as gdpr_templates
import data_rights_center as center


class DataRightsCenterWindow:
    """Easy-to-use Case Management, Broker Directory, and Evidence Export UI."""

    def __init__(self, parent):
        self.window = tk.Toplevel(parent)
        self.window.title('SCHRÖDINGER DATA RIGHTS CENTER')
        self.window.geometry('920x700')
        self.window.minsize(760, 560)
        self.window.transient(parent)

        self.search_var = tk.StringVar()
        self.include_us_var = tk.BooleanVar(value=bool(center.load_wizard_config().get('include_us_unverified_gdpr', False)))
        self.gdpr_action = tk.StringVar(value='auskunft')
        self.gdpr_recipient = tk.StringVar()
        self.gdpr_email = tk.StringVar()
        self.reply_ref = tk.StringVar()

        tabs = ttk.Notebook(self.window)
        tabs.pack(fill='both', expand=True, padx=10, pady=10)

        self.tab_cases = ttk.Frame(tabs, padding=10)
        self.tab_brokers = ttk.Frame(tabs, padding=10)
        self.tab_gdpr = ttk.Frame(tabs, padding=10)
        self.tab_replies = ttk.Frame(tabs, padding=10)

        tabs.add(self.tab_cases, text='1. Fälle & Fristen')
        tabs.add(self.tab_brokers, text='2. Broker-Verzeichnis')
        tabs.add(self.tab_gdpr, text='3. DSGVO-Antrag (Art. 15–77)')
        tabs.add(self.tab_replies, text='4. Antworten & Nachweise')

        self._build_cases_tab()
        self._build_brokers_tab()
        self._build_gdpr_tab()
        self._build_replies_tab()
        self.refresh_cases()
        self.refresh_brokers()

    @staticmethod
    def _text_box(parent, height=12):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True, pady=6)
        box = tk.Text(frame, height=height, wrap='word', state='disabled')
        scroll = ttk.Scrollbar(frame, command=box.yview)
        box.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        box.pack(fill='both', expand=True)
        return box

    @staticmethod
    def _set_text(box, content: str):
        box.configure(state='normal')
        box.delete('1.0', 'end')
        box.insert('1.0', content)
        box.configure(state='disabled')

    def _build_cases_tab(self):
        top = ttk.Frame(self.tab_cases)
        top.pack(fill='x', pady=(0, 6))
        ttk.Button(top, text='Aktualisieren', command=self.refresh_cases).pack(side='left', padx=(0, 4))
        ttk.Button(top, text='Als versendet markieren', command=self.mark_selected_sent).pack(side='left', padx=4)
        ttk.Button(top, text='Löschung unabhängig bestätigen', command=self.verify_selected).pack(side='left', padx=4)
        ttk.Button(top, text='Erinnerungs-Entwürfe', command=self.create_reminders).pack(side='left', padx=4)
        ttk.Button(top, text='Nachweis-ZIP exportieren', command=self.export_zip).pack(side='right')

        self.status_lbl = ttk.Label(self.tab_cases, text='')
        self.status_lbl.pack(anchor='w', pady=(0, 6))

        cols = ('ref', 'broker', 'action', 'state')
        self.case_tree = ttk.Treeview(self.tab_cases, columns=cols, show='headings', height=12)
        for col, title, width in (('ref', 'Referenz', 110), ('broker', 'Empfänger / Broker', 260), ('action', 'Aktion', 140), ('state', 'Status', 280)):
            self.case_tree.heading(col, text=title)
            self.case_tree.column(col, width=width)
        self.case_tree.pack(fill='both', expand=True)
        self.case_tree.bind('<<TreeviewSelect>>', self._on_case_select)

        self.case_detail = self._text_box(self.tab_cases, height=9)

    def _build_brokers_tab(self):
        bar = ttk.Frame(self.tab_brokers)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='Suche:').pack(side='left', padx=(0, 6))
        entry = ttk.Entry(bar, textvariable=self.search_var, width=30)
        entry.pack(side='left', padx=(0, 6))
        entry.bind('<Return>', lambda _e: self.refresh_brokers())
        ttk.Button(bar, text='Suchen', command=self.refresh_brokers).pack(side='left', padx=4)
        ttk.Checkbutton(
            bar,
            text='US-Registry-Broker (DSGVO ungeprüft) einblenden',
            variable=self.include_us_var,
            command=self.refresh_brokers,
        ).pack(side='left', padx=8)

        actions = ttk.Frame(self.tab_brokers)
        actions.pack(fill='x', pady=(0, 6))
        ttk.Button(actions, text='Entwürfe für Top-10 erstellen', command=self.draft_matching_brokers).pack(side='left', padx=(0, 4))
        ttk.Button(actions, text='Isolierten Browser für Formular öffnen', command=self.open_broker_browser).pack(side='left', padx=4)

        cols = ('key', 'name', 'email', 'scope', 'checked')
        self.broker_tree = ttk.Treeview(self.tab_brokers, columns=cols, show='headings', height=16)
        for col, title, width in (
            ('key', 'ID', 140),
            ('name', 'Unternehmen', 240),
            ('email', 'Datenschutz-Kontakt', 220),
            ('scope', 'DSGVO-Status', 160),
            ('checked', 'Geprüft', 95),
        ):
            self.broker_tree.heading(col, text=title)
            self.broker_tree.column(col, width=width)
        self.broker_tree.pack(fill='both', expand=True)

    def _build_gdpr_tab(self):
        form = ttk.Frame(self.tab_gdpr)
        form.pack(fill='x', pady=(0, 8))
        ttk.Label(form, text='DSGVO-Antragstyp:').grid(row=0, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Combobox(
            form,
            state='readonly',
            textvariable=self.gdpr_action,
            values=list(gdpr_templates.REQUESTS.keys()),
            width=36,
        ).grid(row=0, column=1, sticky='w', pady=4)
        ttk.Label(form, text='Empfänger / Unternehmen:').grid(row=1, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Entry(form, textvariable=self.gdpr_recipient, width=42).grid(row=1, column=1, sticky='ew', pady=4)
        ttk.Label(form, text='Datenschutz-E-Mail (optional):').grid(row=2, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Entry(form, textvariable=self.gdpr_email, width=42).grid(row=2, column=1, sticky='ew', pady=4)
        form.columnconfigure(1, weight=1)

        btns = ttk.Frame(self.tab_gdpr)
        btns.pack(fill='x', pady=4)
        ttk.Button(btns, text='Fall & Entwurf lokal anlegen', command=self.create_gdpr_case).pack(side='left', padx=(0, 6))
        ttk.Button(btns, text='Vorlage anzeigen', command=self.preview_gdpr_template).pack(side='left')

        self.gdpr_preview = self._text_box(self.tab_gdpr, height=16)
        self.preview_gdpr_template()

    def _build_replies_tab(self):
        top = ttk.Frame(self.tab_replies)
        top.pack(fill='x', pady=(0, 6))
        ttk.Label(top, text='Fall-Referenz (z.B. req-1a2b3c4d):').pack(side='left', padx=(0, 6))
        ttk.Entry(top, textvariable=self.reply_ref, width=22).pack(side='left', padx=(0, 6))
        ttk.Button(top, text='Antwort lokal klassifizieren', command=self.classify_pasted_reply).pack(side='left', padx=4)
        ttk.Button(top, text='Postfach prüfen (IMAP Read-Only)', command=self.check_imap).pack(side='right')

        ttk.Label(self.tab_replies, text='Broker-Antwort hier einfügen (untrusted input — Links werden nie geöffnet):').pack(anchor='w')
        self.reply_input = tk.Text(self.tab_replies, height=9, wrap='word')
        self.reply_input.pack(fill='x', pady=6)
        self.reply_output = self._text_box(self.tab_replies, height=10)

    def refresh_cases(self):
        for item in self.case_tree.get_children():
            self.case_tree.delete(item)
        status = center.get_status()
        self.status_lbl.configure(
            text=f"Fälle gesamt: {status.get('requests', 0)} | Überfällig: {status.get('overdue_count', 0)} | Isolierter Speicher: {status.get('storage_dir', '')}"
        )
        for case in center.list_cases():
            state_txt = case['state_label'] + (' [ÜBERFÄLLIG]' if case['overdue'] else '')
            self.case_tree.insert('', 'end', iid=case['ref'], values=(case['ref'], case['broker_name'], case['action'], state_txt))

    def _selected_case_ref(self) -> str:
        sel = self.case_tree.selection()
        return sel[0] if sel else ''

    def _on_case_select(self, _event=None):
        ref = self._selected_case_ref()
        if not ref:
            return
        case = next((c for c in center.list_cases() if c['ref'] == ref), None)
        if case:
            self._set_text(self.case_detail, json.dumps(case, indent=2, ensure_ascii=False))

    def mark_selected_sent(self):
        ref = self._selected_case_ref()
        if not ref:
            messagebox.showinfo('Hinweis', 'Bitte zuerst einen Fall auswählen.', parent=self.window)
            return
        try:
            done = center.mark_case_sent([ref])
            self.refresh_cases()
            messagebox.showinfo('Aktualisiert', f'Als versendet markiert: {", ".join(done)}', parent=self.window)
        except Exception as exc:
            messagebox.showerror('Fehler', str(exc), parent=self.window)

    def verify_selected(self):
        ref = self._selected_case_ref()
        if not ref:
            messagebox.showinfo('Hinweis', 'Bitte zuerst einen Fall auswählen.', parent=self.window)
            return
        note = simpledialog.askstring(
            'Löschung unabhängig bestätigen',
            'Nachweis / Prüfnotiz (z.B. eigene Kontrollsuche ohne Treffer):',
            initialvalue='Unabhängig überprüft: kein Eintrag mehr auffindbar',
            parent=self.window,
        )
        if note is None:
            return
        try:
            center.verify_case_erased(ref, note)
            self.refresh_cases()
        except Exception as exc:
            messagebox.showerror('Fehler', str(exc), parent=self.window)

    def create_reminders(self):
        try:
            res = center.create_reminder_drafts()
            self.refresh_cases()
            messagebox.showinfo('Erinnerungen', f"Erstellte Erinnerungs-Entwürfe: {len(res.get('reminders', []))}", parent=self.window)
        except Exception as exc:
            messagebox.showerror('Fehler', str(exc), parent=self.window)

    def export_zip(self):
        dest = filedialog.asksaveasfilename(
            parent=self.window,
            title='Nachweis-ZIP speichern',
            defaultextension='.zip',
            filetypes=[('ZIP-Archiv', '*.zip')],
            initialfile='schroedinger-data-rights-evidence.zip',
        )
        if not dest:
            return
        try:
            out = center.export_evidence_zip(Path(dest))
            messagebox.showinfo('Export abgeschlossen', f'Nachweise gespeichert unter:\n{out}', parent=self.window)
        except Exception as exc:
            messagebox.showerror('Export-Fehler', str(exc), parent=self.window)

    def refresh_brokers(self):
        for item in self.broker_tree.get_children():
            self.broker_tree.delete(item)
        cfg = center.load_wizard_config()
        place = cfg.get('place', 'eu')
        rows = center.list_brokers(
            query=self.search_var.get(),
            place=place,
            include_us_unverified=bool(self.include_us_var.get()),
            limit=200,
        )
        for row in rows:
            contact = row['email'] or row['rights_url'] or row['website']
            self.broker_tree.insert('', 'end', iid=row['key'], values=(row['key'], row['name'], contact, row['gdpr_scope'], row['checked']))

    def draft_matching_brokers(self):
        try:
            made = center.prepare_broker_drafts(limit=10, match=self.search_var.get())
            self.refresh_cases()
            messagebox.showinfo('Entwürfe erstellt', f'{len(made)} lokale Entwürfe erstellt (nichts gesendet).', parent=self.window)
        except Exception as exc:
            messagebox.showerror('Hinweis', str(exc), parent=self.window)

    def open_broker_browser(self):
        sel = self.broker_tree.selection()
        if not sel:
            messagebox.showinfo('Hinweis', 'Bitte zuerst einen Broker in der Liste auswählen.', parent=self.window)
            return
        key = sel[0]
        row = next((b for b in center.list_brokers(query='', include_us_unverified=True, limit=2500) if b['key'] == key), None)
        url = (row or {}).get('rights_url') or (row or {}).get('website') or 'about:blank'
        try:
            info = center.launch_isolated_browser_profile(f'broker-{key}', url)
            messagebox.showinfo(
                'Isolierter Browser gestartet',
                f"{info['browser']} läuft mit isoliertem Profil (PID {info['pid']}):\n{info['profile_dir']}",
                parent=self.window,
            )
        except Exception as exc:
            messagebox.showerror('Browser-Isolation', str(exc), parent=self.window)

    def preview_gdpr_template(self):
        action = self.gdpr_action.get()
        if action in gdpr_templates.REQUESTS:
            self._set_text(self.gdpr_preview, gdpr_templates.render(action))

    def create_gdpr_case(self):
        try:
            req = center.prepare_gdpr_case(
                self.gdpr_action.get(),
                self.gdpr_recipient.get(),
                self.gdpr_email.get(),
            )
            self.refresh_cases()
            self._set_text(self.gdpr_preview, req['body'])
            messagebox.showinfo('Fall angelegt', f"Fall {req['ref']} lokal erstellt (Status: Entwurf).", parent=self.window)
        except Exception as exc:
            messagebox.showerror('Fehler', str(exc), parent=self.window)

    def classify_pasted_reply(self):
        text = self.reply_input.get('1.0', 'end').strip()
        if not text:
            messagebox.showinfo('Hinweis', 'Bitte zuerst den Antworttext einfügen.', parent=self.window)
            return
        try:
            res = center.classify_untrusted_reply(self.reply_ref.get().strip(), text)
            self.refresh_cases()
            self._set_text(self.reply_output, json.dumps(res, indent=2, ensure_ascii=False))
        except Exception as exc:
            messagebox.showerror('Klassifikation', str(exc), parent=self.window)

    def check_imap(self):
        pw = simpledialog.askstring('IMAP Read-Only', 'App-Passwort (wird niemals gespeichert):', show='*', parent=self.window)
        if not pw:
            return
        try:
            res = center.check_mailbox_readonly(password=pw)
            self.refresh_cases()
            self._set_text(self.reply_output, json.dumps(res, indent=2, ensure_ascii=False))
        except Exception as exc:
            messagebox.showerror('IMAP', str(exc), parent=self.window)
