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


HOSTS_BEGIN = '# BEGIN SCHROEDINGER TELEMETRY BLOCK'
HOSTS_END = '# END SCHROEDINGER TELEMETRY BLOCK'
BROKER_TELEMETRY_DOMAINS = (
    'doubleclick.net', 'googlesyndication.com', 'google-analytics.com', 'googletagmanager.com',
    'scorecardresearch.com', 'criteo.com', 'criteo.net', 'taboola.com', 'outbrain.com',
    'adnxs.com', 'rubiconproject.com', 'pubmatic.com', 'openx.net', 'casalemedia.com',
    'demdex.net', 'omtrdc.net', 'rlcdn.com', 'bluekai.com', 'exelator.com', 'krxd.net',
    'quantserve.com', 'liveramp.com', 'tapad.com', 'lotame.com', 'crwdcntrl.net',
    'eyeota.net', 'sharethrough.com', 'teads.tv', 'triplelift.com', 'adsrvr.org',
    'bidswitch.net', 'mathtag.com', 'nexac.com', 'acxiom-online.com',
    'telemetry.mozilla.org', 'incoming.telemetry.mozilla.org',
    'vortex.data.microsoft.com', 'settings-win.data.microsoft.com',
)


def _hosts_path() -> str:
    return r'C:\Windows\System32\drivers\etc\hosts' if platform.system().lower() == 'windows' else '/etc/hosts'


def telemetry_status() -> dict:
    """Check whether the SCHRÖDINGER broker/telemetry block is active in the system hosts file."""
    path = _hosts_path()
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        active = HOSTS_BEGIN in text and HOSTS_END in text
        return {'active': active, 'hosts_path': path, 'domains_count': len(BROKER_TELEMETRY_DOMAINS)}
    except OSError as exc:
        return {'active': False, 'hosts_path': path, 'error': str(exc)}


def _strip_block(text: str) -> str:
    lines = text.splitlines()
    out, inside = [], False
    for line in lines:
        if line.strip() == HOSTS_BEGIN:
            inside = True
            continue
        if line.strip() == HOSTS_END:
            inside = False
            continue
        if not inside:
            out.append(line)
    return '\n'.join(out).rstrip() + '\n'


def apply_telemetry_block() -> dict:
    """Sinkhole known data-broker & tracker telemetry domains in the system hosts file."""
    import tempfile
    path = _hosts_path()
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        base = _strip_block(fh.read())
    block_lines = [HOSTS_BEGIN]
    for dom in BROKER_TELEMETRY_DOMAINS:
        block_lines.append(f'0.0.0.0 {dom}')
        block_lines.append(f':: {dom}')
    block_lines.append(HOSTS_END)
    new_text = base + '\n' + '\n'.join(block_lines) + '\n'
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', delete=False) as tmp:
        tmp.write(new_text)
        tmp_path = tmp.name
    try:
        if platform.system().lower() == 'linux':
            proc = _run_elevated(['install', '-m', '644', tmp_path, path])
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or 'Hosts-Aktualisierung fehlgeschlagen')
        else:
            raise RuntimeError('Direktes Schreiben in hosts wird auf diesem System nicht automatisch ausgeführt.')
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    return {'active': True, 'domains_blocked': len(BROKER_TELEMETRY_DOMAINS), 'hosts_path': path}


def reset_telemetry_block() -> dict:
    """Remove only the SCHRÖDINGER telemetry block from the system hosts file."""
    import tempfile
    path = _hosts_path()
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        new_text = _strip_block(fh.read())
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', delete=False) as tmp:
        tmp.write(new_text)
        tmp_path = tmp.name
    try:
        if platform.system().lower() == 'linux':
            proc = _run_elevated(['install', '-m', '644', tmp_path, path])
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or 'Hosts-Zurücksetzen fehlgeschlagen')
        else:
            raise RuntimeError('Direktes Zurücksetzen wird auf diesem System nicht automatisch ausgeführt.')
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    return {'active': False, 'hosts_path': path}
