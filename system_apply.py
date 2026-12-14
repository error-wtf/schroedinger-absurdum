"""Cross-platform OS-level DNS & Broker Telemetry apply/rollback (Linux, Windows, macOS)."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile

from shield_setup import dns_plan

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


def _sys() -> str:
    return platform.system().lower()


def _hosts_path() -> str:
    return r'C:\Windows\System32\drivers\etc\hosts' if _sys() == 'windows' else '/etc/hosts'


def _active_nm_connection() -> str | None:
    if not shutil.which('nmcli'):
        return None
    proc = subprocess.run(
        ['nmcli', '-t', '-f', 'NAME,TYPE,DEVICE', 'connection', 'show', '--active'],
        capture_output=True, text=True, timeout=10, check=False,
    )
    if proc.returncode != 0:
        return None
    for line in proc.stdout.splitlines():
        parts = line.split(':')
        if len(parts) >= 3 and parts[1] in ('802-3-ethernet', '802-11-wireless', 'ethernet', 'wifi'):
            return parts[0]
    return None


def _active_windows_interface() -> str | None:
    no_win = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    proc = subprocess.run(
        ['netsh', 'interface', 'show', 'interface'],
        capture_output=True, text=True, timeout=10, check=False, creationflags=no_win,
    )
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            low = line.lower()
            if ('connected' in low or 'verbunden' in low) and ('dedicated' in low or 'dediziert' in low):
                return line.strip().split(None, 3)[-1]
    ps = subprocess.run(
        ['powershell', '-NoProfile', '-Command',
         "(Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | Select-Object -First 1 -ExpandProperty Name)"],
        capture_output=True, text=True, timeout=10, check=False, creationflags=no_win,
    )
    name = (ps.stdout or '').strip()
    return name or None


def _active_macos_services() -> list[str]:
    proc = subprocess.run(
        ['networksetup', '-listallnetworkservices'],
        capture_output=True, text=True, timeout=10, check=False,
    )
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines()[1:] if line.strip() and not line.strip().startswith('*')]


def _run_elevated(cmd: list[str]) -> subprocess.CompletedProcess:
    sys_name = _sys()
    if sys_name == 'linux':
        if hasattr(os, 'geteuid') and os.geteuid() == 0:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if shutil.which('pkexec'):
            return subprocess.run(['pkexec', *cmd], capture_output=True, text=True, timeout=120, check=False)
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if sys_name == 'darwin':
        if hasattr(os, 'geteuid') and os.geteuid() == 0:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        quoted = ' '.join("'" + arg.replace("'", "'\\''") + "'" for arg in cmd)
        return subprocess.run(
            ['osascript', '-e', f'do shell script "{quoted}" with administrator privileges'],
            capture_output=True, text=True, timeout=120, check=False,
        )
    if sys_name == 'windows':
        no_win = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False, creationflags=no_win)
        if proc.returncode == 0:
            return proc
        ps_args = ' '.join('"' + a.replace('"', '`"') + '"' for a in cmd[1:])
        ps_script = (
            f'$p = Start-Process -FilePath "{cmd[0]}" -ArgumentList \'{ps_args}\' '
            '-Verb RunAs -Wait -PassThru -WindowStyle Hidden; exit $p.ExitCode'
        )
        return subprocess.run(
            ['powershell', '-NoProfile', '-Command', ps_script],
            capture_output=True, text=True, timeout=120, check=False, creationflags=no_win,
        )
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)


def current_dns_summary() -> dict:
    """Read actual current system DNS configuration across Linux, Windows, and macOS."""
    sys_name = _sys()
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
                    capture_output=True, text=True, timeout=10, check=False,
                )
                return {'platform': 'linux', 'tool': 'nmcli', 'connection': conn, 'raw': proc.stdout.strip()}
    elif sys_name == 'windows':
        proc = subprocess.run(['netsh', 'interface', 'ip', 'show', 'dns'], capture_output=True, text=True, timeout=10, check=False)
        return {'platform': 'windows', 'tool': 'netsh', 'raw': proc.stdout.strip()}
    elif sys_name == 'darwin':
        proc = subprocess.run(['scutil', '--dns'], capture_output=True, text=True, timeout=10, check=False)
        return {'platform': 'macos', 'tool': 'scutil', 'raw': '\n'.join(proc.stdout.splitlines()[:25])}
    return {'platform': sys_name, 'tool': 'unknown', 'raw': 'Manuelle Prüfung in den Netzwerkeinstellungen.'}


def apply_dns(choice: str = 'adguard-public', primary: str = '', secondary: str = '') -> dict:
    """Actually apply the selected DNS profile on Linux, Windows, or macOS."""
    sys_name = _sys()
    plan_plat = 'macos' if sys_name == 'darwin' else (sys_name if sys_name in ('linux', 'windows') else 'linux')
    plan = dns_plan(plan_plat, choice, 'dns', primary, secondary)
    if choice in ('keep', 'skip'):
        return {'applied': False, 'message': 'Bestehender DNS wurde unverändert beibehalten.', 'plan': plan}

    ipv4_servers = [s for s in plan['servers'] if ':' not in s]
    if not ipv4_servers:
        raise ValueError('Keine gültige IPv4-DNS-Adresse für die Systemkonfiguration.')

    if sys_name == 'linux':
        conn = _active_nm_connection()
        if not conn:
            raise RuntimeError('Keine aktive NetworkManager-Verbindung (LAN/WLAN) gefunden.')
        mod = _run_elevated(['nmcli', 'connection', 'modify', conn, 'ipv4.dns', ' '.join(ipv4_servers), 'ipv4.ignore-auto-dns', 'yes'])
        if mod.returncode != 0:
            raise RuntimeError(mod.stderr.strip() or mod.stdout.strip() or 'nmcli modify fehlgeschlagen')
        up = _run_elevated(['nmcli', 'connection', 'up', conn])
        if up.returncode != 0:
            raise RuntimeError(up.stderr.strip() or up.stdout.strip() or 'nmcli up fehlgeschlagen')
        return {'applied': True, 'connection': conn, 'servers': ipv4_servers, 'message': f'DNS auf {conn} umgestellt.'}

    if sys_name == 'windows':
        iface = _active_windows_interface()
        if not iface:
            raise RuntimeError('Kein aktiver Windows-Netzwerkadapter gefunden.')
        r1 = _run_elevated(['netsh', 'interface', 'ipv4', 'set', 'dnsservers', f'name={iface}', 'static', ipv4_servers[0], 'primary'])
        if r1.returncode != 0:
            raise RuntimeError(r1.stderr.strip() or r1.stdout.strip() or 'netsh set dns fehlgeschlagen')
        if len(ipv4_servers) > 1:
            _run_elevated(['netsh', 'interface', 'ipv4', 'add', 'dnsservers', f'name={iface}', ipv4_servers[1], 'index=2'])
        return {'applied': True, 'connection': iface, 'servers': ipv4_servers, 'message': f'DNS auf {iface} umgestellt.'}

    if sys_name == 'darwin':
        services = _active_macos_services()
        if not services:
            raise RuntimeError('Kein aktiver macOS-Netzwerkdienst gefunden.')
        for svc in services:
            res = _run_elevated(['networksetup', '-setdnsservers', svc, *ipv4_servers])
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or res.stdout.strip() or f'networksetup fehlgeschlagen für {svc}')
        return {'applied': True, 'services': services, 'servers': ipv4_servers, 'message': 'macOS DNS umgestellt.'}

    raise RuntimeError(f'Automatische DNS-Umstellung auf {sys_name} nicht verfügbar.')


def reset_dns() -> dict:
    """Restore automatic DHCP DNS on Linux, Windows, or macOS."""
    sys_name = _sys()
    if sys_name == 'linux':
        conn = _active_nm_connection()
        if not conn:
            raise RuntimeError('Keine aktive NetworkManager-Verbindung gefunden.')
        mod = _run_elevated(['nmcli', 'connection', 'modify', conn, 'ipv4.dns', '', 'ipv4.ignore-auto-dns', 'no'])
        if mod.returncode != 0:
            raise RuntimeError(mod.stderr.strip() or mod.stdout.strip() or 'nmcli reset fehlgeschlagen')
        _run_elevated(['nmcli', 'connection', 'up', conn])
        return {'reset': True, 'connection': conn, 'message': f'DNS auf {conn} wieder auf DHCP zurückgesetzt.'}

    if sys_name == 'windows':
        iface = _active_windows_interface()
        if not iface:
            raise RuntimeError('Kein aktiver Windows-Netzwerkadapter gefunden.')
        res = _run_elevated(['netsh', 'interface', 'ipv4', 'set', 'dnsservers', f'name={iface}', 'dhcp'])
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or res.stdout.strip() or 'netsh reset fehlgeschlagen')
        return {'reset': True, 'connection': iface, 'message': f'DNS auf {iface} auf DHCP zurückgesetzt.'}

    if sys_name == 'darwin':
        services = _active_macos_services()
        for svc in services:
            _run_elevated(['networksetup', '-setdnsservers', svc, 'Empty'])
        return {'reset': True, 'services': services, 'message': 'macOS DNS auf DHCP zurückgesetzt.'}

    raise RuntimeError(f'Zurücksetzen auf {sys_name} nicht verfügbar.')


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


def _write_hosts(new_text: str) -> None:
    path = _hosts_path()
    sys_name = _sys()
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', delete=False) as tmp:
        tmp.write(new_text)
        tmp_path = tmp.name
    try:
        if sys_name in ('linux', 'darwin'):
            proc = _run_elevated(['install', '-m', '644', tmp_path, path])
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or 'Hosts-Aktualisierung fehlgeschlagen')
            if sys_name == 'darwin':
                _run_elevated(['dscacheutil', '-flushcache'])
        elif sys_name == 'windows':
            try:
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write(new_text)
            except PermissionError:
                proc = _run_elevated(['cmd', '/c', 'copy', '/Y', tmp_path, path])
                if proc.returncode != 0:
                    raise RuntimeError('Hosts-Aktualisierung unter Windows erfordert Administrator-Rechte.')
            subprocess.run(['ipconfig', '/flushdns'], capture_output=True, check=False)
        else:
            raise RuntimeError(f'Hosts-Schreiben auf {sys_name} nicht unterstützt.')
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def apply_telemetry_block() -> dict:
    """Sinkhole known data-broker & tracker telemetry domains in the system hosts file."""
    path = _hosts_path()
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        base = _strip_block(fh.read())
    block_lines = [HOSTS_BEGIN]
    for dom in BROKER_TELEMETRY_DOMAINS:
        block_lines.append(f'0.0.0.0 {dom}')
        block_lines.append(f':: {dom}')
    block_lines.append(HOSTS_END)
    _write_hosts(base + '\n' + '\n'.join(block_lines) + '\n')
    return {'active': True, 'domains_blocked': len(BROKER_TELEMETRY_DOMAINS), 'hosts_path': path}


def reset_telemetry_block() -> dict:
    """Remove only the SCHRÖDINGER telemetry block from the system hosts file."""
    path = _hosts_path()
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        new_text = _strip_block(fh.read())
    _write_hosts(new_text)
    return {'active': False, 'hosts_path': path}
