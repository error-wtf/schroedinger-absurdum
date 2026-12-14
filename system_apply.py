"""Real OS-level DNS & Hosts protection apply/rollback helpers (with explicit user action)."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess

from shield_setup import PUBLIC_PROFILES, dns_plan


def _active_nm_connection() -> str | None:
    if not shutil.which('nmcli'):
        return None
    proc = subprocess.run(
        ['nmcli', '-t', '-f', 'NAME,TYPE,DEVICE', 'connection', 'show', '--active'],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if proc.returncode != 0:
        return None
    for line in proc.stdout.splitlines():
        parts = line.split(':')
        if len(parts) >= 3 and parts[1] in ('802-3-ethernet', '802-11-wireless', 'ethernet', 'wifi'):
            return parts[0]
    return None


def _run_elevated(cmd: list[str]) -> subprocess.CompletedProcess:
    if os.geteuid() == 0 if hasattr(os, 'geteuid') else False:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if shutil.which('pkexec'):
        return subprocess.run(['pkexec', *cmd], capture_output=True, text=True, timeout=120, check=False)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)


def current_dns_summary() -> dict:
    """Read actual current system DNS configuration."""
    sys_name = platform.system().lower()
    if sys_name == 'linux':
        if shutil.which('resolvectl'):
            proc = subprocess.run(['resolvectl', 'dns'], capture_output=True, text=True, timeout=10, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                return {'platform': 'linux', 'tool': 'resolvectl', 'raw': proc.stdout.strip()}
        if shutil.which('nmcli'):
            conn = _active_nm_connection()
            if conn:
                proc = subprocess.run(
                    ['nmcli', '-f', 'IP4.DNS,IP6.DNS', 'connection', 'show', conn],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                return {'platform': 'linux', 'tool': 'nmcli', 'connection': conn, 'raw': proc.stdout.strip()}
    return {'platform': sys_name, 'tool': 'unknown', 'raw': 'Manuelle Prüfung in den Netzwerkeinstellungen.'}


def apply_dns(choice: str = 'adguard-public', primary: str = '', secondary: str = '') -> dict:
    """Actually apply the selected DNS profile to the active OS network adapter."""
    sys_name = platform.system().lower()
    plan = dns_plan(sys_name if sys_name in ('linux', 'windows', 'darwin') else 'linux', choice, 'dns', primary, secondary)
    if choice in ('keep', 'skip'):
        return {'applied': False, 'message': 'Bestehender DNS wurde unverändert beibehalten.', 'plan': plan}

    ipv4_servers = [s for s in plan['servers'] if ':' not in s]
    if not ipv4_servers:
        raise ValueError('Keine gültige IPv4-DNS-Adresse für die Systemkonfiguration.')

    if sys_name == 'linux':
        conn = _active_nm_connection()
        if not conn:
            raise RuntimeError('Keine aktive NetworkManager-Verbindung (LAN/WLAN) gefunden.')
        dns_str = ' '.join(ipv4_servers)
        mod = _run_elevated(['nmcli', 'connection', 'modify', conn, 'ipv4.dns', dns_str, 'ipv4.ignore-auto-dns', 'yes'])
        if mod.returncode != 0:
            raise RuntimeError(mod.stderr.strip() or mod.stdout.strip() or 'nmcli modify fehlgeschlagen')
        up = _run_elevated(['nmcli', 'connection', 'up', conn])
        if up.returncode != 0:
            raise RuntimeError(up.stderr.strip() or up.stdout.strip() or 'nmcli up fehlgeschlagen')
        return {
            'applied': True,
            'connection': conn,
            'servers': ipv4_servers,
            'message': f'DNS auf {conn} erfolgreich auf {", ".join(ipv4_servers)} umgestellt.',
            'observed': current_dns_summary(),
        }

    raise RuntimeError(f'Automatische DNS-Umstellung wird auf {sys_name} noch nicht direkt ausgeführt; nutze den angezeigten Plan.')


def reset_dns() -> dict:
    """Restore automatic DHCP DNS on the active network adapter."""
    sys_name = platform.system().lower()
    if sys_name == 'linux':
        conn = _active_nm_connection()
        if not conn:
            raise RuntimeError('Keine aktive NetworkManager-Verbindung gefunden.')
        mod = _run_elevated(['nmcli', 'connection', 'modify', conn, 'ipv4.dns', '', 'ipv4.ignore-auto-dns', 'no'])
        if mod.returncode != 0:
            raise RuntimeError(mod.stderr.strip() or mod.stdout.strip() or 'nmcli reset fehlgeschlagen')
        up = _run_elevated(['nmcli', 'connection', 'up', conn])
        if up.returncode != 0:
            raise RuntimeError(up.stderr.strip() or up.stdout.strip() or 'nmcli up fehlgeschlagen')
        return {
            'reset': True,
            'connection': conn,
            'message': f'DNS auf {conn} wieder auf Standard (DHCP) zurückgesetzt.',
            'observed': current_dns_summary(),
        }
    raise RuntimeError(f'Automatisches Zurücksetzen wird auf {sys_name} nicht direkt ausgeführt.')
