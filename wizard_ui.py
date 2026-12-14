"""Easy-to-use First-Run Setup Wizard for SCHRÖDINGER ABSURDUM."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import data_rights_center as center
from data_rights_core import laws
from platform_support import detect_platform
from shield_setup import DNS_CHOICES, dns_plan

BG = '#191e1b'
PANEL = '#252d27'
TEXT = '#e5e8df'
ACCENT = '#dbf0b2'


class FirstRunWizard:
    """Guided, completely voluntary onboarding across Prevention, Obfuscation, Erasure, and Enforcement."""

    def __init__(self, parent, on_complete=None):
        self.parent = parent
        self.on_complete = on_complete
        self.window = tk.Toplevel(parent)
        self.window.title('SCHRÖDINGER ABSURDUM — Ersteinrichtung')
        self.window.geometry('720x620')
        self.window.minsize(640, 520)
        self.window.configure(background=BG)
        self.window.transient(parent)

        self.cfg = center.load_wizard_config()
        self.dns_choice = tk.StringVar(value=DNS_CHOICES['keep'])
        self.erasure_opt_in = tk.BooleanVar(value=bool(self.cfg.get('erasure_opt_in', False)))
        self.place = tk.StringVar(value=self.cfg.get('place', 'eu'))
        self.name = tk.StringVar()
        self.email = tk.StringVar()
        self.reply_only = tk.BooleanVar(value=False)
        self.email2 = tk.StringVar()
        self.include_us = tk.BooleanVar(value=bool(self.cfg.get('include_us_unverified_gdpr', False)))
        self.auto_drafts = tk.BooleanVar(value=bool(self.cfg.get('auto_drafts', True)))
        self.send_approval = tk.BooleanVar(value=True)
        self.deadline_monitoring = tk.BooleanVar(value=bool(self.cfg.get('deadline_monitoring', True)))

        self._build_ui()

    def _build_ui(self):
        header = tk.Frame(self.window, bg=BG)
        header.pack(fill='x', padx=20, pady=(16, 8))
        tk.Label(
            header,
            text='WHO ARE YOU? · Ersteinrichtung',
            bg=BG,
            fg=ACCENT,
            font=('TkDefaultFont', 16, 'bold'),
        ).pack(anchor='w')
        tk.Label(
            header,
            text='Alles bleibt lokal unter deiner Kontrolle. Keine automatische Datenübermittlung.',
            bg=BG,
            fg=TEXT,
        ).pack(anchor='w', pady=(2, 0))

        self.notebook = ttk.Notebook(self.window)
        self.notebook.pack(fill='both', expand=True, padx=20, pady=8)

        self._build_prevention_tab()
        self._build_erasure_tab()
        self._build_profile_tab()

        footer = tk.Frame(self.window, bg=BG)
        footer.pack(fill='x', padx=20, pady=(6, 16))
        ttk.Button(footer, text='Überspringen', command=self.skip).pack(side='left')
        self.finish_btn = ttk.Button(footer, text='Einrichtung abschließen', command=self.finish)
        self.finish_btn.pack(side='right')
        self.next_btn = ttk.Button(footer, text='Weiter →', command=self.next_tab)
        self.next_btn.pack(side='right', padx=(0, 6))
        self.prev_btn = ttk.Button(footer, text='← Zurück', command=self.prev_tab)
        self.prev_btn.pack(side='right', padx=(0, 6))

    def prev_tab(self):
        idx = self.notebook.index(self.notebook.select())
        if idx > 0:
            self.notebook.select(idx - 1)

    def next_tab(self):
        idx = self.notebook.index(self.notebook.select())
        if idx < self.notebook.index('end') - 1:
            self.notebook.select(idx + 1)

    def _build_prevention_tab(self):
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text='1. Prevention & Obfuscation')
        ttk.Label(
            tab,
            text='Schutz vor Tracking (PREVENTION) & Profilverschleierung (OBFUSCATION)',
            font=('TkDefaultFont', 11, 'bold'),
        ).pack(anchor='w', pady=(0, 8))
        ttk.Label(
            tab,
            text=(
                '• Personas & lokale KI sind sofort offline einsatzbereit (48 Starter-Personas).\n'
                '• DNS-Schutz ändert niemals ungefragt deine Systemeinstellungen.\n'
                '• Optional kannst du hier eine DNS-Vorschau für dein System auswählen:'
            ),
            wraplength=640,
        ).pack(anchor='w', pady=(0, 10))
        ttk.Combobox(
            tab,
            state='readonly',
            textvariable=self.dns_choice,
            values=tuple(DNS_CHOICES.values()),
            width=66,
        ).pack(anchor='w', fill='x', pady=(0, 10))
        self.dns_preview = tk.Label(tab, text='', justify='left', wraplength=640)
        self.dns_preview.pack(anchor='w', pady=4)
        ttk.Button(tab, text='DNS-Plan vorschauen (ohne Änderung)', command=self._preview_dns).pack(anchor='w', pady=4)

    def _preview_dns(self):
        choice_key = next((k for k, v in DNS_CHOICES.items() if v == self.dns_choice.get()), 'keep')
        plat = detect_platform()['platform']
        plan = dns_plan(plat, choice_key)
        self.dns_preview.configure(
            text=f"Plattform: {plat} | Hinweis: {plan['adapter']}\nSystem geändert: {plan['system_changed']}"
        )

    def _build_erasure_tab(self):
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text='2. Erasure (Freiwillig)')
        ttk.Label(
            tab,
            text='Möchtest du SCHRÖDINGER auch dabei helfen lassen, deine bereits bei Datenhändlern gespeicherten personenbezogenen Daten löschen zu lassen?',
            font=('TkDefaultFont', 11, 'bold'),
            wraplength=640,
        ).pack(anchor='w', pady=(0, 10))
        ttk.Checkbutton(
            tab,
            text='Ja, Data Rights Center für Löschanfragen aktivieren (jederzeit widerrufbar)',
            variable=self.erasure_opt_in,
        ).pack(anchor='w', pady=(0, 12))

        ttk.Label(tab, text='Rechtsraum auswählen:').pack(anchor='w')
        place_values = [f'{k} — {v[0]}' for k, v in laws.PLACES.items()]
        self.place_combo = ttk.Combobox(tab, state='readonly', values=place_values, width=60)
        current_idx = next((i for i, k in enumerate(laws.PLACES) if k == self.place.get()), 0)
        self.place_combo.current(current_idx)
        self.place_combo.pack(anchor='w', pady=(4, 12))

        ttk.Checkbutton(
            tab,
            text='Automatische Entwurfserstellung für passende Datenbroker anbieten (sendet nichts)',
            variable=self.auto_drafts,
        ).pack(anchor='w', pady=2)
        ttk.Checkbutton(
            tab,
            text='Versand nur nach ausdrücklicher Freigabe (kein unkontrollierter Serienversand)',
            variable=self.send_approval,
        ).pack(anchor='w', pady=2)
        ttk.Checkbutton(
            tab,
            text='Fristenüberwachung (30/45 Tage) aktivieren',
            variable=self.deadline_monitoring,
        ).pack(anchor='w', pady=2)
        ttk.Checkbutton(
            tab,
            text='US-Datenbroker ohne bestätigte DSGVO-Zuständigkeit ebenfalls anzeigen',
            variable=self.include_us,
        ).pack(anchor='w', pady=2)

    def _build_profile_tab(self):
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text='3. Datenminimierung & Postfach')
        ttk.Label(
            tab,
            text='Datenminimierung (nur für echte DSGVO-/Löschanträge — strikt getrennt von Personas)',
            font=('TkDefaultFont', 11, 'bold'),
            wraplength=640,
        ).pack(anchor='w', pady=(0, 6))
        ttk.Label(
            tab,
            text=(
                '• Keine Pflicht zur E-Mail-Konfiguration: Entwürfe lassen sich auch lokal speichern oder im Mail-Client öffnen.\n'
                '• Optional: Separates Datenschutz-Postfach für Antworten nutzen (reply-only).\n'
                '• SCHRÖDINGER fragt niemals nach Ausweiskopien und sendet nichts ohne deine Freigabe.'
            ),
            wraplength=640,
        ).pack(anchor='w', pady=(0, 12))

        form = ttk.Frame(tab)
        form.pack(fill='x')
        rows = [
            ('Vollständiger Name (optional, falls Erasure aktiv):', self.name),
            ('E-Mail-Adresse (für Antworten / Versand):', self.email),
            ('Bisherige E-Mail (falls separates Datenschutz-Postfach):', self.email2),
        ]
        for idx, (label, var) in enumerate(rows):
            ttk.Label(form, text=label).grid(row=idx, column=0, sticky='w', pady=4, padx=(0, 8))
            ttk.Entry(form, textvariable=var, width=38).grid(row=idx, column=1, sticky='ew', pady=4)
        form.columnconfigure(1, weight=1)
        ttk.Checkbutton(
            tab,
            text='Separates Datenschutz-Postfach (reply-only): Nur bisherige Adresse zur Zuordnung nennen',
            variable=self.reply_only,
        ).pack(anchor='w', pady=(8, 0))

    def skip(self):
        cfg = center.load_wizard_config()
        cfg['completed'] = True
        center.save_wizard_config(cfg)
        self.window.destroy()
        if self.on_complete:
            self.on_complete(cfg)

    def finish(self):
        place_key = self.place_combo.get().split(' — ', 1)[0].strip() or 'eu'
        opt_in = bool(self.erasure_opt_in.get())
        if opt_in and (self.name.get().strip() or self.email.get().strip()):
            if not (self.name.get().strip() and self.email.get().strip()):
                messagebox.showwarning(
                    'Ersteinrichtung',
                    'Für ein Erasure-Profil bitte Name und E-Mail-Adresse angeben (oder Felder leer lassen und später im Data Rights Center ausfüllen).',
                    parent=self.window,
                )
                return
            try:
                center.configure_profile(
                    name=self.name.get().strip(),
                    email=self.email.get().strip(),
                    place=place_key,
                    email2=self.email2.get().strip(),
                    reply_only=bool(self.reply_only.get()),
                )
            except Exception as exc:
                messagebox.showerror('Ersteinrichtung', str(exc), parent=self.window)
                return

        cfg = {
            'completed': True,
            'erasure_opt_in': opt_in,
            'place': place_key,
            'include_us_unverified_gdpr': bool(self.include_us.get()),
            'auto_drafts': bool(self.auto_drafts.get()),
            'send_approval_required': bool(self.send_approval.get()),
            'deadline_monitoring': bool(self.deadline_monitoring.get()),
            'mailbox_configured': False,
        }
        center.save_wizard_config(cfg)
        self.window.destroy()
        if self.on_complete:
            self.on_complete(cfg)
