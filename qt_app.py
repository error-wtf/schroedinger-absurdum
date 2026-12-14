"""Native Qt6 Desktop Application for SCHRÖDINGER ABSURDUM (zero browser UI)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import autopilot
import data_rights as gdpr_templates
import data_rights_center as center
import engine
from snapshot_updates import active_snapshot
import system_apply

ROOT = Path(__file__).resolve().parent

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #101512;
    color: #edf2eb;
    font-family: "Inter", "Segoe UI", "Ubuntu", sans-serif;
    font-size: 13px;
}
QListWidget#Sidebar {
    background-color: #161d18;
    border: none;
    border-right: 1px solid #28342c;
    padding: 8px;
    outline: 0;
}
QListWidget#Sidebar::item {
    padding: 12px 14px;
    border-radius: 8px;
    margin-bottom: 4px;
    color: #b7c7bc;
}
QListWidget#Sidebar::item:selected {
    background-color: #212d25;
    color: #c8f282;
    font-weight: 600;
}
QFrame.Card {
    background-color: #161d18;
    border: 1px solid #28342c;
    border-radius: 12px;
}
QLabel.Title {
    font-size: 20px;
    font-weight: 700;
    color: #c8f282;
}
QLabel.Subtitle {
    color: #9bb0a1;
    font-size: 12px;
}
QPushButton {
    background-color: #212d25;
    color: #edf2eb;
    border: 1px solid #324237;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2a3a2f;
}
QPushButton.Primary {
    background-color: #c8f282;
    color: #10190d;
    border: none;
}
QPushButton.Primary:hover {
    background-color: #d6f79c;
}
QPushButton.Danger {
    background-color: #3d1e1e;
    color: #ffb4ae;
    border: 1px solid #692c2c;
}
QLineEdit, QComboBox, QTextEdit {
    background-color: #0d120f;
    color: #edf2eb;
    border: 1px solid #2b3830;
    border-radius: 8px;
    padding: 7px 10px;
}
QTableWidget {
    background-color: #0d120f;
    border: 1px solid #28342c;
    border-radius: 8px;
    gridline-color: #232e27;
}
QHeaderView::section {
    background-color: #161d18;
    color: #9bb0a1;
    border: none;
    border-bottom: 1px solid #28342c;
    padding: 8px;
    font-weight: 600;
}
QProgressBar {
    background-color: #0d120f;
    border: 1px solid #28342c;
    border-radius: 6px;
    text-align: center;
    height: 16px;
}
QProgressBar::chunk {
    background-color: #c8f282;
    border-radius: 5px;
}
"""


class AutopilotWorker(QThread):
    progress = Signal(int, str)
    finished_report = Signal(dict)
    failed = Signal(str)

    def __init__(self, params: dict):
        super().__init__()
        self.params = params

    def run(self):
        try:
            self.progress.emit(15, '1/4 Prevention: DNS & Broker-Telemetrie prüfen...')
            if self.params.get('apply_dns') and self.params.get('dns_choice') not in ('keep', 'skip'):
                system_apply.apply_dns(
                    self.params['dns_choice'],
                    self.params.get('dns_primary', ''),
                )
            if self.params.get('block_telemetry'):
                system_apply.apply_telemetry_block()

            self.progress.emit(35, '2/4 Obfuscation: Personas & Loop aktivieren...')
            name = self.params.get('name', '').strip()
            email = self.params.get('email', '').strip()
            if name and email:
                center.configure_profile(name=name, email=email, place=self.params.get('place', 'eu'))

            self.progress.emit(65, '3/4 Erasure & 4/4 Enforcement ausführen...')
            report = autopilot.AUTOPILOT.run_cycle(
                dns_choice=self.params.get('dns_choice', 'adguard-public'),
                dns_primary=self.params.get('dns_primary', ''),
                launch_browser=False,
                include_international=bool(self.params.get('include_international')),
                auto_draft_limit=500,
                auto_send=bool(self.params.get('auto_send')),
                auto_imap=bool(self.params.get('auto_imap')),
                smtp_password=self.params.get('password', ''),
            )
            if self.params.get('obf_loop'):
                import real_obfuscation
                report['pillars']['obfuscation']['loop'] = real_obfuscation.OBFUSCATION_LOOP.start(
                    interval_seconds=6.0, batch_size=2
                )
            if self.params.get('background'):
                autopilot.AUTOPILOT.start_background(
                    interval_seconds=900,
                    dns_choice=self.params.get('dns_choice', 'adguard-public'),
                    include_international=bool(self.params.get('include_international')),
                    auto_send=bool(self.params.get('auto_send')),
                    auto_imap=bool(self.params.get('auto_imap')),
                    smtp_password=self.params.get('password', ''),
                )
            self.progress.emit(100, 'Autopilot abgeschlossen — alle 4 Säulen aktiv.')
            self.finished_report.emit(report)
        except Exception as exc:
            self.failed.emit(str(exc))


class ObfuscationWorker(QThread):
    finished_rows = Signal(list)
    failed = Signal(str)

    def __init__(self, count: int = 6):
        super().__init__()
        self.count = count

    def run(self):
        try:
            import real_obfuscation
            rows = real_obfuscation.run_real_obfuscation(count=self.count, delay_seconds=0.3)
            self.finished_rows.emit(rows)
        except Exception as exc:
            self.failed.emit(str(exc))


class CallableWorker(QThread):
    finished_obj = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.finished_obj.emit(self.fn())
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SCHRÖDINGER ABSURDUM — WHO ARE YOU?')
        self.resize(1120, 740)
        self.setMinimumSize(900, 620)
        self._apply_icon()
        self.worker: AutopilotWorker | None = None

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left sidebar
        side_box = QWidget()
        side_box.setFixedWidth(250)
        side_box.setStyleSheet('background-color: #161d18; border-right: 1px solid #28342c;')
        side_layout = QVBoxLayout(side_box)
        side_layout.setContentsMargins(12, 16, 12, 16)

        brand = QHBoxLayout()
        logo = QLabel()
        png = ROOT / 'assets' / 'who-are-you.png'
        if png.is_file():
            logo.setPixmap(QPixmap(str(png)).scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand.addWidget(logo)
        title_col = QVBoxLayout()
        t1 = QLabel('SCHRÖDINGER')
        t1.setStyleSheet('font-weight: 700; font-size: 15px; color: #c8f282; border: none;')
        t2 = QLabel('WHO ARE YOU? · ERROR.WTF')
        t2.setStyleSheet('font-size: 10px; color: #9bb0a1; border: none;')
        title_col.addWidget(t1)
        title_col.addWidget(t2)
        brand.addLayout(title_col)
        brand.addStretch()
        side_layout.addLayout(brand)

        self.nav = QListWidget()
        self.nav.setObjectName('Sidebar')
        for label in (
            '0. Autopilot (Vollautomatisch)',
            '1. Prevention (System-DNS)',
            '2. Obfuscation (Personas)',
            '3. & 4. Erasure & Enforcement',
        ):
            self.nav.addItem(label)
        side_layout.addWidget(self.nav, 1)

        foot = QLabel('Lokal & isoliert\n~/.schroedinger/data_rights')
        foot.setStyleSheet('color: #7d9183; font-size: 11px; border: none; padding: 6px;')
        side_layout.addWidget(foot)
        root_layout.addWidget(side_box)

        # Right stacked pages
        self.pages = QStackedWidget()
        root_layout.addWidget(self.pages, 1)

        self._build_autopilot_page()
        self._build_prevention_page()
        self._build_obfuscation_page()
        self._build_erasure_page()

        self.nav.currentRowChanged.connect(self._on_tab_changed)
        self.nav.setCurrentRow(0)
        self._refresh_all()

    def _apply_icon(self):
        ico = ROOT / 'assets' / 'icon.ico'
        png = ROOT / 'assets' / 'who-are-you.png'
        chosen = ico if (sys.platform == 'win32' and ico.is_file()) else (png if png.is_file() else ico)
        if chosen.is_file():
            icon = QIcon(str(chosen))
            self.setWindowIcon(icon)
            app = QApplication.instance()
            if app is not None:
                app.setWindowIcon(icon)

    @staticmethod
    def _card() -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setProperty('class', 'Card')
        frame.setObjectName('Card')
        frame.setStyleSheet('QFrame#Card { background-color: #161d18; border: 1px solid #28342c; border-radius: 12px; }')
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        return frame, lay

    def _on_tab_changed(self, idx: int):
        self.pages.setCurrentIndex(idx)
        if idx == 1:
            self.refresh_dns()
        elif idx == 3:
            self.refresh_cases()

    def _build_autopilot_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)

        hdr = QLabel('VOLLAUTOMATISCHER 4-SÄULEN-AUTOPILOT')
        hdr.setStyleSheet('font-size: 20px; font-weight: 700; color: #c8f282;')
        lay.addWidget(hdr)
        sub = QLabel('Richtet DNS-Schutz, Persona-Obfuscation, EU-Datenbroker-Löschanfragen und Fristenüberwachung automatisch ein.')
        sub.setStyleSheet('color: #9bb0a1;')
        lay.addWidget(sub)

        cols = QHBoxLayout()
        c1, l1 = self._card()
        l1.addWidget(QLabel('<b>Optionale Nutzerdaten (nur für echte DSGVO-Anträge)</b>'))
        form = QFormLayout()
        self.auto_name = QLineEdit()
        self.auto_name.setPlaceholderText('Max Mustermann')
        self.auto_email = QLineEdit()
        self.auto_email.setPlaceholderText('max@example.org')
        self.auto_place = QComboBox()
        for code, title in (('eu', 'EU / EWR (DSGVO)'), ('uk', 'UK GDPR'), ('switzerland', 'Schweiz (FADP)'), ('california', 'Kalifornien (CCPA)')):
            self.auto_place.addItem(title, code)
        self.auto_mail_user = QLineEdit()
        self.auto_mail_user.setPlaceholderText('Optional: Login-Name (falls anders als E-Mail)')
        self.auto_pass = QLineEdit()
        self.auto_pass.setEchoMode(QLineEdit.Password)
        self.auto_pass.setPlaceholderText('App-Passwort (nur im RAM, für Auto-Versand)')
        self.auto_pass.textChanged.connect(self._on_password_typed)
        self.auto_smtp_host = QLineEdit()
        self.auto_smtp_host.setPlaceholderText('Optional: SMTP-Server (z.B. smtp.gmx.net)')
        form.addRow('Name:', self.auto_name)
        form.addRow('E-Mail:', self.auto_email)
        form.addRow('Mail-Benutzer:', self.auto_mail_user)
        form.addRow('Rechtsraum:', self.auto_place)
        form.addRow('App-Passwort:', self.auto_pass)
        form.addRow('SMTP-Server:', self.auto_smtp_host)
        l1.addLayout(form)
        cols.addWidget(c1)

        c2, l2 = self._card()
        l2.addWidget(QLabel('<b>Automatik-Steuerung</b>'))
        self.auto_dns = QComboBox()
        self.auto_dns.addItem('System-DNS beibehalten', 'keep')
        self.auto_dns.addItem('AdGuard DNS (Standard — Werbung & Tracker blockieren)', 'adguard-public')
        self.auto_dns.addItem('AdGuard Family Protection', 'adguard-family')
        l2.addWidget(self.auto_dns)
        self.chk_apply_dns = QCheckBox('System-DNS jetzt direkt umstellen (fragt OS-Passwort)')
        self.chk_telemetry = QCheckBox('Broker- & Tracker-Telemetrie auf System deaktivieren')
        self.chk_obf_loop = QCheckBox('Obfuscation dauerhaft im Loop laufen lassen')
        self.chk_obf_loop.setChecked(True)
        self.chk_international = QCheckBox('Maximale Löschung: Auch internationale Datenbroker einbeziehen')
        self.chk_send = QCheckBox('Erstellte Entwürfe automatisch per SMTP senden')
        self.chk_imap = QCheckBox('Broker-Antworten per Read-Only IMAP prüfen')
        self.chk_bg = QCheckBox('Hintergrund-Autopilot aktiv halten (Fristen & Erinnerungen)')
        self.chk_bg.setChecked(True)
        for cb in (self.chk_apply_dns, self.chk_telemetry, self.chk_obf_loop, self.chk_international, self.chk_send, self.chk_imap, self.chk_bg):
            l2.addWidget(cb)
        l2.addStretch()
        cols.addWidget(c2)
        lay.addLayout(cols)

        btn_row = QHBoxLayout()
        self.btn_start = QPushButton('AUTOPILOT JETZT STARTEN')
        self.btn_start.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700; padding: 12px 22px; border-radius: 8px;')
        self.btn_start.clicked.connect(self.start_autopilot)
        self.btn_stop = QPushButton('Hintergrund stoppen')
        self.btn_stop.setStyleSheet('background-color: #3d1e1e; color: #ffb4ae; border: 1px solid #692c2c;')
        self.btn_stop.clicked.connect(self.stop_autopilot)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        lay.addWidget(self.progress_bar)

        self.auto_log = QTextEdit()
        self.auto_log.setReadOnly(True)
        lay.addWidget(self.auto_log, 1)
        self.pages.addWidget(page)

    def _build_prevention_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)

        hdr = QLabel('1. PREVENTION — Echter System-DNS')
        hdr.setStyleSheet('font-size: 20px; font-weight: 700; color: #c8f282;')
        lay.addWidget(hdr)

        c, l = self._card()
        self.dns_choice = QComboBox()
        self.dns_choice.addItem('AdGuard DNS (94.140.14.14 / 94.140.15.15)', 'adguard-public')
        self.dns_choice.addItem('AdGuard Family (94.140.14.15 / 94.140.15.16)', 'adguard-family')
        self.dns_choice.addItem('Eigener DNS / Pi-hole', 'custom')
        self.dns_custom_ip = QLineEdit()
        self.dns_custom_ip.setPlaceholderText('Eigene DNS-IP (z.B. 192.168.1.2)')
        l.addWidget(self.dns_choice)
        l.addWidget(self.dns_custom_ip)

        row = QHBoxLayout()
        b_apply = QPushButton('DNS auf System anwenden')
        b_apply.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700;')
        b_apply.clicked.connect(self.apply_system_dns)
        b_reset = QPushButton('Standard-DNS (DHCP) wiederherstellen')
        b_reset.clicked.connect(self.reset_system_dns)
        b_refresh = QPushButton('Aktuellen DNS auslesen')
        b_refresh.clicked.connect(self.refresh_dns)
        row.addWidget(b_apply)
        row.addWidget(b_reset)
        row.addWidget(b_refresh)
        l.addLayout(row)

        tel_row = QHBoxLayout()
        self.hosts_profile = QComboBox()
        self.hosts_profile.addItem('OS-Optimiert (Windows 25k kompakt / Linux 120k maximal)', 'auto')
        self.hosts_profile.addItem('Schnell / Ausgewogen (25.000 Domains)', 'balanced')
        self.hosts_profile.addItem('Maximal (120.000 Domains — AdGuard + HaGeZi + StevenBlack)', 'maximal')
        self.hosts_profile.addItem('UFW Firewall-Block (Linux ohne /etc/hosts)', 'ufw')
        tel_row.addWidget(self.hosts_profile)
        b_tel_on = QPushButton('Broker- & AdGuard-Telemetrie blocken (Hosts)')
        b_tel_on.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700;')
        b_tel_on.clicked.connect(self.enable_telemetry_block)
        b_tel_off = QPushButton('Telemetrie-Block aufheben')
        b_tel_off.clicked.connect(self.disable_telemetry_block)
        tel_row.addWidget(b_tel_on)
        tel_row.addWidget(b_tel_off)
        l.addLayout(tel_row)
        lay.addWidget(c)

        self.dns_status_box = QTextEdit()
        self.dns_status_box.setReadOnly(True)
        lay.addWidget(self.dns_status_box, 1)
        self.pages.addWidget(page)

    def _build_obfuscation_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)

        hdr = QLabel('2. OBFUSCATION — 48 Personas & Isolierter Browser')
        hdr.setStyleSheet('font-size: 20px; font-weight: 700; color: #c8f282;')
        lay.addWidget(hdr)

        row = QHBoxLayout()
        b_loop_on = QPushButton('Obfuscation-Loop starten')
        b_loop_on.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700;')
        b_loop_on.clicked.connect(self.start_obf_loop)
        b_loop_off = QPushButton('Loop stoppen')
        b_loop_off.setStyleSheet('background-color: #3d1e1e; color: #ffb4ae; border: 1px solid #692c2c;')
        b_loop_off.clicked.connect(self.stop_obf_loop)
        b_real = QPushButton('Einzelne Runde senden')
        b_real.clicked.connect(self.run_real_obfuscation)
        b_browser = QPushButton('Isolierten Browser öffnen')
        b_browser.clicked.connect(self.open_isolated_browser)
        for b in (b_loop_on, b_loop_off, b_real, b_browser):
            row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)

        self.persona_box = QTextEdit()
        self.persona_box.setReadOnly(True)
        lay.addWidget(self.persona_box, 1)
        self.pages.addWidget(page)

    def _build_erasure_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)

        hdr = QLabel('3. & 4. ERASURE & ENFORCEMENT — Data Rights Center')
        hdr.setStyleSheet('font-size: 20px; font-weight: 700; color: #c8f282;')
        lay.addWidget(hdr)

        top = QHBoxLayout()
        self.gdpr_action = QComboBox()
        for k in gdpr_templates.REQUESTS:
            self.gdpr_action.addItem(k)
        self.gdpr_recipient = QLineEdit()
        self.gdpr_recipient.setPlaceholderText('Empfänger / Datenbroker')
        self.gdpr_email = QLineEdit()
        self.gdpr_email.setPlaceholderText('Datenschutz-E-Mail (optional)')
        b_add = QPushButton('DSGVO-Fall anlegen')
        b_add.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700;')
        b_add.clicked.connect(self.create_gdpr_case)
        top.addWidget(self.gdpr_action)
        top.addWidget(self.gdpr_recipient, 1)
        top.addWidget(self.gdpr_email, 1)
        top.addWidget(b_add)
        lay.addLayout(top)

        flt = QHBoxLayout()
        self.case_filter_text = QLineEdit()
        self.case_filter_text.setPlaceholderText('Suchen (Broker, Referenz, Aktion)...')
        self.case_filter_text.textChanged.connect(self._render_filtered_cases)
        self.case_status_filter = QComboBox()
        self.case_status_filter.addItem('Alle Status', 'all')
        self.case_status_filter.addItem('Offen / Entwurf', 'draft')
        self.case_status_filter.addItem('Versendet', 'sent')
        self.case_status_filter.addItem('Bestätigt / Gelöscht', 'done')
        self.case_status_filter.addItem('Überfällig', 'overdue')
        self.case_status_filter.currentIndexChanged.connect(self._render_filtered_cases)
        self.case_summary_lbl = QLabel('Lade Fälle...')
        self.case_summary_lbl.setStyleSheet('color: #c8f282; font-weight: 600;')
        b_rel = QPushButton('Aktualisieren')
        b_rel.clicked.connect(self.refresh_cases)
        flt.addWidget(self.case_filter_text, 1)
        flt.addWidget(self.case_status_filter)
        flt.addWidget(self.case_summary_lbl, 1)
        flt.addWidget(b_rel)
        lay.addLayout(flt)

        self.case_table = QTableWidget(0, 4)
        self.case_table.setHorizontalHeaderLabels(['Referenz', 'Empfänger', 'Aktion', 'Status'])
        self.case_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.case_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.case_table.setSelectionMode(QTableWidget.SingleSelection)
        hdr_view = self.case_table.horizontalHeader()
        hdr_view.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr_view.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr_view.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr_view.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        lay.addWidget(self.case_table, 1)

        from PySide6.QtWidgets import QGridLayout
        actions = QGridLayout()
        actions.setSpacing(8)
        self.b_send_all = QPushButton('Alle offenen Anträge jetzt senden')
        self.b_send_all.setStyleSheet('background-color: #c8f282; color: #10190d; font-weight: 700;')
        self.b_send_all.clicked.connect(self.send_all_pending)
        b_sent = QPushButton('Als versendet markieren')
        b_sent.clicked.connect(self.mark_selected_sent)
        b_ver = QPushButton('Löschung unabhängig bestätigen')
        b_ver.clicked.connect(self.verify_selected)
        b_rem = QPushButton('Erinnerungen prüfen')
        b_rem.clicked.connect(self.create_reminders)
        b_esc = QPushButton('Eskalation (Art. 77 Beschwerde)')
        b_esc.clicked.connect(self.escalate_cases)
        b_zip = QPushButton('Nachweis-ZIP exportieren')
        b_zip.clicked.connect(self.export_zip)
        for idx, b in enumerate((self.b_send_all, b_sent, b_ver, b_rem, b_esc, b_zip)):
            actions.addWidget(b, idx // 3, idx % 3)
        lay.addLayout(actions)
        self._cached_cases = []
        self.pages.addWidget(page)

    def send_all_pending(self):
        import os
        host = self.auto_smtp_host.text().strip()
        if host:
            os.environ['FDB_SMTP_HOST'] = host
        else:
            os.environ.pop('FDB_SMTP_HOST', None)
        mail_user = self.auto_mail_user.text().strip()
        if mail_user:
            os.environ['FDB_SMTP_USER'] = mail_user
        else:
            os.environ.pop('FDB_SMTP_USER', None)
        pw = self.auto_pass.text().strip()
        if not pw:
            QMessageBox.information(
                self,
                'Versand starten',
                'Bitte auf Seite „0. Autopilot“ zuerst Name, E-Mail und App-Passwort eingeben — oder starte dort direkt den Autopilot.',
            )
            self.nav.setCurrentRow(0)
            return
        self.b_send_all.setEnabled(False)
        self.case_summary_lbl.setText('Sende offene Anträge per SMTP im Hintergrund...')
        self._dr_worker = CallableWorker(lambda: center.send_approved_drafts(limit=50, password=pw))

        def _done(res):
            self.b_send_all.setEnabled(True)
            self.refresh_cases()
            QMessageBox.information(self, 'Anträge gesendet', f"Erfolgreich versendet: {len(res.get('sent', []))}")

        def _err(msg):
            self.b_send_all.setEnabled(True)
            self.refresh_cases()
            QMessageBox.warning(self, 'SMTP-Versand', msg)

        self._dr_worker.finished_obj.connect(_done)
        self._dr_worker.failed.connect(_err)
        self._dr_worker.start()

    def _refresh_all(self):
        if not center.list_cases():
            center.auto_populate_eu_recipients(limit=500, include_forms=True)
        self.auto_log.setPlainText(json.dumps(center.get_status(), indent=2, ensure_ascii=False))
        self.load_persona_sample()
        self.refresh_cases()

    def _on_password_typed(self, text: str):
        has_pw = bool(text.strip())
        if has_pw:
            self.chk_send.setChecked(True)
            self.chk_imap.setChecked(True)

    def start_obf_loop(self):
        import real_obfuscation
        from PySide6.QtCore import QTimer
        res = real_obfuscation.OBFUSCATION_LOOP.start(interval_seconds=5.0, batch_size=2)
        self.persona_box.setPlainText('Obfuscation-Loop gestartet (alle 5s reale Anfragen)...\n' + json.dumps(res, indent=2))
        if not hasattr(self, '_obf_timer'):
            self._obf_timer = QTimer(self)
            self._obf_timer.timeout.connect(self._poll_obf_loop)
        self._obf_timer.start(2000)

    def _poll_obf_loop(self):
        import real_obfuscation
        loop = real_obfuscation.OBFUSCATION_LOOP
        if not loop.running:
            if hasattr(self, '_obf_timer'):
                self._obf_timer.stop()
            return
        self.persona_box.setPlainText(
            f'Obfuscation-Loop AKTIV · Bisher gesendet: {loop.total_sent}\n\n'
            + json.dumps(loop.last_batch, indent=2, ensure_ascii=False)
        )

    def stop_obf_loop(self):
        import real_obfuscation
        res = real_obfuscation.OBFUSCATION_LOOP.stop()
        if hasattr(self, '_obf_timer'):
            self._obf_timer.stop()
        self.persona_box.append('\nObfuscation-Loop gestoppt: ' + json.dumps(res))

    def enable_telemetry_block(self):
        prof = (self.hosts_profile.currentData() if hasattr(self, 'hosts_profile') else 'auto') or 'auto'
        self.dns_status_box.setPlainText(f'Aktiviere Telemetrie-Block ({prof})...')
        fn = system_apply.apply_ufw_telemetry_block if prof == 'ufw' else (lambda: system_apply.apply_telemetry_block(profile=prof))
        self._tel_worker = CallableWorker(fn)
        self._tel_worker.finished_obj.connect(lambda res: self.dns_status_box.setPlainText(json.dumps(res, indent=2, ensure_ascii=False)))
        self._tel_worker.failed.connect(lambda m: QMessageBox.warning(self, 'Telemetrie-Block', m))
        self._tel_worker.start()

    def disable_telemetry_block(self):
        prof = (self.hosts_profile.currentData() if hasattr(self, 'hosts_profile') else 'auto') or 'auto'
        self.dns_status_box.setPlainText('Hebe Telemetrie-Block auf...')
        fn = system_apply.reset_ufw_telemetry_block if prof == 'ufw' else system_apply.reset_telemetry_block
        self._tel_worker = CallableWorker(fn)
        self._tel_worker.finished_obj.connect(lambda res: self.dns_status_box.setPlainText(json.dumps(res, indent=2, ensure_ascii=False)))
        self._tel_worker.failed.connect(lambda m: QMessageBox.warning(self, 'Telemetrie-Block', m))
        self._tel_worker.start()

    def run_real_obfuscation(self):
        self.persona_box.setPlainText('Sende reale Obfuscation-Anfragen über Personas...')
        self.obf_worker = ObfuscationWorker(count=6)
        self.obf_worker.finished_rows.connect(
            lambda rows: self.persona_box.setPlainText(json.dumps(rows, indent=2, ensure_ascii=False))
        )
        self.obf_worker.failed.connect(lambda err: QMessageBox.warning(self, 'Obfuscation', err))
        self.obf_worker.start()

    def start_autopilot(self):
        import os
        if self.worker and self.worker.isRunning():
            return
        host = self.auto_smtp_host.text().strip()
        if host:
            os.environ['FDB_SMTP_HOST'] = host
        else:
            os.environ.pop('FDB_SMTP_HOST', None)
        mail_user = self.auto_mail_user.text().strip()
        if mail_user:
            os.environ['FDB_SMTP_USER'] = mail_user
        else:
            os.environ.pop('FDB_SMTP_USER', None)
        self.btn_start.setEnabled(False)
        params = {
            'name': self.auto_name.text(),
            'email': self.auto_email.text(),
            'place': self.auto_place.currentData(),
            'password': self.auto_pass.text(),
            'dns_choice': self.auto_dns.currentData(),
            'apply_dns': self.chk_apply_dns.isChecked(),
            'block_telemetry': self.chk_telemetry.isChecked(),
            'obf_loop': self.chk_obf_loop.isChecked(),
            'include_international': self.chk_international.isChecked(),
            'auto_send': self.chk_send.isChecked(),
            'auto_imap': self.chk_imap.isChecked(),
            'background': self.chk_bg.isChecked(),
        }
        self.worker = AutopilotWorker(params)
        self.worker.progress.connect(lambda pct, msg: (self.progress_bar.setValue(pct), self.auto_log.append(msg)))
        self.worker.finished_report.connect(self._on_autopilot_done)
        self.worker.failed.connect(self._on_autopilot_error)
        self.worker.start()

    def _on_autopilot_done(self, report: dict):
        self.btn_start.setEnabled(True)
        self.auto_log.setPlainText(json.dumps(report, indent=2, ensure_ascii=False))
        self.refresh_cases()

    def _on_autopilot_error(self, err: str):
        self.btn_start.setEnabled(True)
        QMessageBox.warning(self, 'Autopilot', err)

    def stop_autopilot(self):
        import real_obfuscation
        autopilot.AUTOPILOT.stop_background()
        real_obfuscation.OBFUSCATION_LOOP.stop()
        self.progress_bar.setValue(0)
        self.auto_log.append('Hintergrund-Autopilot & Obfuscation-Loop gestoppt.')

    def refresh_dns(self):
        payload = {'dns': system_apply.current_dns_summary(), 'telemetry_block': system_apply.telemetry_status()}
        self.dns_status_box.setPlainText(json.dumps(payload, indent=2, ensure_ascii=False))

    def apply_system_dns(self):
        try:
            res = system_apply.apply_dns(self.dns_choice.currentData(), self.dns_custom_ip.text().strip())
            self.dns_status_box.setPlainText(json.dumps(res, indent=2, ensure_ascii=False))
        except Exception as exc:
            QMessageBox.warning(self, 'DNS-Konfiguration', str(exc))

    def reset_system_dns(self):
        try:
            res = system_apply.reset_dns()
            self.dns_status_box.setPlainText(json.dumps(res, indent=2, ensure_ascii=False))
        except Exception as exc:
            QMessageBox.warning(self, 'DNS zurücksetzen', str(exc))

    def load_persona_sample(self):
        snap = active_snapshot(engine.DATA_ROOT / '.snapshots')
        rows = engine.sample_local(engine.ROOT, engine.DATA_ROOT, 8, snapshot=snap)
        self.persona_box.setPlainText('\n\n'.join(f"{r['persona']}\n{r['query']}" for r in rows))

    def open_isolated_browser(self):
        try:
            info = center.launch_isolated_browser_profile('schroedinger-isolated')
            QMessageBox.information(self, 'Isolierter Browser', f"{info['browser']} gestartet:\n{info['profile_dir']}")
        except Exception as exc:
            QMessageBox.warning(self, 'Isolierter Browser', str(exc))

    def refresh_cases(self):
        if getattr(self, '_cases_worker', None) and self._cases_worker.isRunning():
            return
        self.case_summary_lbl.setText('Lade Fälle...')
        self._cases_worker = CallableWorker(center.list_cases)

        def _loaded(cases):
            self._cached_cases = cases or []
            self._render_filtered_cases()

        self._cases_worker.finished_obj.connect(_loaded)
        self._cases_worker.failed.connect(lambda m: self.case_summary_lbl.setText(f'Fehler: {m}'))
        self._cases_worker.start()

    def _render_filtered_cases(self):
        cases = getattr(self, '_cached_cases', [])
        q = self.case_filter_text.text().strip().lower() if hasattr(self, 'case_filter_text') else ''
        st = self.case_status_filter.currentData() if hasattr(self, 'case_status_filter') else 'all'

        draft_n = sum(1 for c in cases if c.get('state') in ('draft', 'created', 'pending'))
        sent_n = sum(1 for c in cases if c.get('state') in ('sent', 'received', 'reminded'))
        done_n = sum(1 for c in cases if c.get('state') in ('done', 'verified_erased'))
        over_n = sum(1 for c in cases if c.get('overdue'))

        filtered = []
        for c in cases:
            if st == 'draft' and c.get('state') not in ('draft', 'created', 'pending'):
                continue
            if st == 'sent' and c.get('state') not in ('sent', 'received', 'reminded'):
                continue
            if st == 'done' and c.get('state') not in ('done', 'verified_erased'):
                continue
            if st == 'overdue' and not c.get('overdue'):
                continue
            if q and q not in f"{c.get('ref','')} {c.get('broker_name','')} {c.get('action','')} {c.get('state_label','')}".lower():
                continue
            filtered.append(c)

        visible = filtered[:250]
        self.case_summary_lbl.setText(
            f'Gesamt: {len(cases)} | Offen: {draft_n} | Gesendet: {sent_n} | Gelöscht: {done_n} | Überfällig: {over_n} '
            f'(Anzeige: {len(visible)}/{len(filtered)})'
        )
        self.case_table.setUpdatesEnabled(False)
        try:
            self.case_table.setRowCount(len(visible))
            for row_idx, c in enumerate(visible):
                self.case_table.setItem(row_idx, 0, QTableWidgetItem(c['ref']))
                self.case_table.setItem(row_idx, 1, QTableWidgetItem(c['broker_name']))
                self.case_table.setItem(row_idx, 2, QTableWidgetItem(c['action']))
                state_txt = c['state_label'] + (' [ÜBERFÄLLIG]' if c['overdue'] else '')
                self.case_table.setItem(row_idx, 3, QTableWidgetItem(state_txt))
        finally:
            self.case_table.setUpdatesEnabled(True)

    def _selected_ref(self) -> str:
        row = self.case_table.currentRow()
        if row < 0:
            return ''
        item = self.case_table.item(row, 0)
        return item.text() if item else ''

    def _run_case_op(self, title: str, fn, on_ok=None):
        self.case_summary_lbl.setText(f'{title}...')
        self._op_worker = CallableWorker(fn)

        def _done(res):
            self.refresh_cases()
            if on_ok:
                on_ok(res)

        self._op_worker.finished_obj.connect(_done)
        self._op_worker.failed.connect(lambda m: (self.refresh_cases(), QMessageBox.warning(self, title, m)))
        self._op_worker.start()

    def create_gdpr_case(self):
        act = self.gdpr_action.currentText()
        rec = self.gdpr_recipient.text()
        eml = self.gdpr_email.text()
        self._run_case_op('DSGVO-Fall', lambda: center.prepare_gdpr_case(act, rec, eml))

    def mark_selected_sent(self):
        ref = self._selected_ref()
        if not ref:
            return
        self._run_case_op('Status', lambda: center.mark_case_sent([ref]))

    def verify_selected(self):
        ref = self._selected_ref()
        if not ref:
            return
        self._run_case_op('Verifikation', lambda: center.verify_case_erased(ref, 'Unabhängig über Desktop-App bestätigt'))

    def create_reminders(self):
        self._run_case_op(
            'Erinnerungen',
            center.create_reminder_drafts,
            lambda res: QMessageBox.information(self, 'Erinnerungen', f"Erstellt: {len((res or {}).get('reminders', []))}"),
        )

    def escalate_cases(self):
        self._run_case_op(
            'Eskalation',
            center.escalate_overdue_and_refused,
            lambda res: QMessageBox.information(self, 'Eskalation (Art. 77)', f"Erstellt: {len((res or {}).get('escalations', []))}"),
        )

    def export_zip(self):
        dest, _ = QFileDialog.getSaveFileName(self, 'Nachweis-ZIP speichern', 'schroedinger-evidence.zip', 'ZIP (*.zip)')
        if not dest:
            return
        self._run_case_op(
            'Export',
            lambda: center.export_evidence_zip(Path(dest)),
            lambda _: QMessageBox.information(self, 'Export', f'Gespeichert unter:\n{dest}'),
        )


def main(argv: list[str] | None = None) -> None:
    if argv and '--tk' in argv:
        from desktop import main as tk_main
        tk_main()
        return
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('wtf.error.schroedinger.absurdum')
        except Exception:
            pass
    app = QApplication(sys.argv[:1])
    app.setStyleSheet(DARK_QSS)
    win = MainWindow()
    win.show()
    app.exec()


if __name__ == '__main__':
    main()
