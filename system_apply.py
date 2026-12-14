"""Cross-platform OS-level DNS & Broker Telemetry apply/rollback (Linux, Windows, macOS)."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile

import re
import time
import urllib.request
from pathlib import Path

from shield_setup import dns_plan

HOSTS_BEGIN = '# BEGIN SCHROEDINGER TELEMETRY BLOCK'
HOSTS_END = '# END SCHROEDINGER TELEMETRY BLOCK'
BROKER_TELEMETRY_DOMAINS = (
    # Data Brokers & People Search
    'acxiom-online.com', 'acxiom.com', 'rlcdn.com', 'liveramp.com', 'bluekai.com',
    'demdex.net', 'omtrdc.net', 'exelator.com', 'krxd.net', 'lotame.com', 'crwdcntrl.net',
    'eyeota.net', 'tapad.com', 'nexac.com', 'experian.com', 'equifax.com', 'transunion.com',
    'lexisnexis.com', 'spokeo.com', 'whitepages.com', 'beenverified.com', 'truthfinder.com',
    'intelius.com', 'radaris.com', 'mylife.com', 'zoominfo.com', 'clearbit.com', 'apollo.io',
    'lusha.com', 'pipl.com', 'fullcontact.com', 'towerdata.com', 'infogroup.com', 'neustar.biz',
    # Ad-Tech & Cross-Site Tracking
    'doubleclick.net', 'googlesyndication.com', 'google-analytics.com', 'googletagmanager.com',
    'googleadservices.com', 'pagead2.googlesyndication.com', 'adservice.google.com',
    'scorecardresearch.com', 'criteo.com', 'criteo.net', 'taboola.com', 'outbrain.com',
    'adnxs.com', 'rubiconproject.com', 'pubmatic.com', 'openx.net', 'casalemedia.com',
    'quantserve.com', 'sharethrough.com', 'teads.tv', 'triplelift.com', 'adsrvr.org',
    'bidswitch.net', 'mathtag.com', 'appnexus.com', 'chartbeat.com', 'hotjar.com',
    'mixpanel.com', 'amplitude.com', 'segment.io', 'segment.com', 'branch.io', 'adjust.com',
    'appsflyer.com', 'kochava.com', 'singular.net', 'flurry.com', 'bugsnag.com',
    'newrelic.com', 'mediamath.com', 'advertising.com', 'adform.net', 'smartadserver.com',
    # Windows & Microsoft Telemetry
    'vortex.data.microsoft.com', 'vortex-win.data.microsoft.com', 'settings-win.data.microsoft.com',
    'telemetry.microsoft.com', 'watson.telemetry.microsoft.com', 'oca.telemetry.microsoft.com',
    'sqm.telemetry.microsoft.com', 'wes.df.telemetry.microsoft.com', 'rad.msn.com', 'ads.msn.com',
    'activity.windows.com', 'edge.activity.windows.com', 'feedback.windows.com',
    'diagnostics.support.microsoft.com', 'v10.events.data.microsoft.com',
    # Android, OEM, Apple & Social Tracking
    'app-measurement.com', 'firebaselogging-pa.googleapis.com', 'analytics.query.yahoo.com',
    'tracking.miui.com', 'data.mistat.xiaomi.com', 'data.mistat.intl.xiaomi.com',
    'sdkconfig.ad.xiaomi.com', 'samsungcloudsolution.com', 'smetrics.samsung.com',
    'nmetrics.samsung.com', 'analytics.samsungknox.com', 'metrics.icloud.com',
    'metrics.apple.com', 'iadsdk.apple.com', 'advertising.apple.com',
    'log.tiktokv.com', 'analytics.tiktok.com', 'pixel.facebook.com', 'an.facebook.com',
    # Browser Telemetry
    'telemetry.mozilla.org', 'incoming.telemetry.mozilla.org', 'tiles.services.mozilla.com',
)

ADGUARD_BLOCKLIST_URLS = (
    'https://adguardteam.github.io/AdGuardSDNSFilter/Filters/filter.txt',
    'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/domains/light.txt',
    'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/domains/native.winoffice.txt',
    'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/domains/native.samsung.txt',
    'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/domains/native.xiaomi.txt',
    'https://raw.githubusercontent.com/hagezi/dns-blocklists/main/domains/native.huawei.txt',
    'https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts',
)

_DOMAIN_RE = re.compile(r'^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$')
_SAFE_EXCLUSIONS = frozenset({
    'localhost', 'localhost.localdomain', 'local', 'broadcasthost',
    'ip6-localhost', 'ip6-loopback', 'ip6-localnet', 'ip6-mcastprefix',
    'ip6-allnodes', 'ip6-allrouters', 'ip6-allhosts',
})


def _blocklist_cache_file() -> Path:
    base = Path(os.environ.get('SCHROEDINGER_DATA_DIR') or (Path.home() / '.schroedinger'))
    folder = base / 'blocklists'
    folder.mkdir(parents=True, exist_ok=True)
    return folder / 'adguard_merged.txt'


def _parse_blocklist_text(text: str) -> list[str]:
    """Parse AdGuard ||domain^, hosts-file (0.0.0.0/127.0.0.1), or plain domain lists."""
    found: list[str] = []
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip().lower()
        if not line or line.startswith(('!', '[', '@@', '/')):
            continue
        if line.startswith('||') and '^' in line:
            cand = line[2:].split('^', 1)[0].split('$', 1)[0].strip('.')
        else:
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ('0.0.0.0', '127.0.0.1', '::', '::1'):
                cand = parts[1].strip('.')
            elif len(parts) == 1:
                cand = parts[0].strip('.')
            else:
                continue
        if cand and cand not in _SAFE_EXCLUSIONS and _DOMAIN_RE.match(cand):
            found.append(cand)
    return found


def collect_telemetry_domains(fetch_lists: bool = False, max_domains: int = 120_000, timeout: float = 6.0) -> list[str]:
    """Return deduplicated broker + AdGuard/HaGeZi/StevenBlack telemetry domains."""
    cache = _blocklist_cache_file()
    domains: set[str] = set(BROKER_TELEMETRY_DOMAINS)
    if cache.is_file():
        try:
            age = time.time() - cache.stat().st_mtime
            cached = [line.strip() for line in cache.read_text(encoding='utf-8', errors='replace').splitlines() if line.strip()]
            domains.update(cached)
            if age < 86400 and len(cached) > 100:
                fetch_lists = False
        except OSError:
            pass
    if fetch_lists:
        fetched: set[str] = set()
        for url in ADGUARD_BLOCKLIST_URLS:
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'SchroedingerAbsurdum/1.0'})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = resp.read(16 * 1024 * 1024).decode('utf-8', errors='replace')
                fetched.update(_parse_blocklist_text(body))
            except Exception:
                continue
        if fetched:
            domains.update(fetched)
            ordered_cache = sorted(domains)[:max_domains]
            try:
                cache.write_text('\n'.join(ordered_cache) + '\n', encoding='utf-8')
            except OSError:
                pass
    return sorted(domains)[:max_domains]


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
    ipv6_servers = [s for s in plan['servers'] if ':' in s]
    if not ipv4_servers:
        raise ValueError('Keine gültige IPv4-DNS-Adresse für die Systemkonfiguration.')

    if sys_name == 'linux':
        conn = _active_nm_connection()
        if not conn:
            raise RuntimeError('Keine aktive NetworkManager-Verbindung (LAN/WLAN) gefunden.')
        args = ['nmcli', 'connection', 'modify', conn, 'ipv4.dns', ' '.join(ipv4_servers), 'ipv4.ignore-auto-dns', 'yes']
        if ipv6_servers:
            args += ['ipv6.dns', ' '.join(ipv6_servers), 'ipv6.ignore-auto-dns', 'yes']
        mod = _run_elevated(args)
        if mod.returncode != 0:
            raise RuntimeError(mod.stderr.strip() or mod.stdout.strip() or 'nmcli modify fehlgeschlagen')
        up = _run_elevated(['nmcli', 'connection', 'up', conn])
        if up.returncode != 0:
            raise RuntimeError(up.stderr.strip() or up.stdout.strip() or 'nmcli up fehlgeschlagen')
        return {'applied': True, 'connection': conn, 'servers': ipv4_servers + ipv6_servers, 'message': f'DNS auf {conn} umgestellt.'}

    if sys_name == 'windows':
        iface = _active_windows_interface()
        if not iface:
            raise RuntimeError('Kein aktiver Windows-Netzwerkadapter gefunden.')
        r1 = _run_elevated(['netsh', 'interface', 'ipv4', 'set', 'dnsservers', f'name={iface}', 'static', ipv4_servers[0], 'primary'])
        if r1.returncode != 0:
            raise RuntimeError(r1.stderr.strip() or r1.stdout.strip() or 'netsh set dns fehlgeschlagen')
        if len(ipv4_servers) > 1:
            _run_elevated(['netsh', 'interface', 'ipv4', 'add', 'dnsservers', f'name={iface}', ipv4_servers[1], 'index=2'])
        if ipv6_servers:
            _run_elevated(['netsh', 'interface', 'ipv6', 'set', 'dnsservers', f'name={iface}', 'static', ipv6_servers[0], 'primary'])
            if len(ipv6_servers) > 1:
                _run_elevated(['netsh', 'interface', 'ipv6', 'add', 'dnsservers', f'name={iface}', ipv6_servers[1], 'index=2'])
        subprocess.run(['ipconfig', '/flushdns'], capture_output=True, check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return {'applied': True, 'connection': iface, 'servers': ipv4_servers + ipv6_servers, 'message': f'DNS auf {iface} umgestellt.'}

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
        mod = _run_elevated(['nmcli', 'connection', 'modify', conn, 'ipv4.dns', '', 'ipv4.ignore-auto-dns', 'no', 'ipv6.dns', '', 'ipv6.ignore-auto-dns', 'no'])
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
        _run_elevated(['netsh', 'interface', 'ipv6', 'set', 'dnsservers', f'name={iface}', 'dhcp'])
        subprocess.run(['ipconfig', '/flushdns'], capture_output=True, check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return {'reset': True, 'connection': iface, 'message': f'DNS auf {iface} auf DHCP zurückgesetzt.'}

    if sys_name == 'darwin':
        services = _active_macos_services()
        for svc in services:
            _run_elevated(['networksetup', '-setdnsservers', svc, 'Empty'])
        return {'reset': True, 'services': services, 'message': 'macOS DNS auf DHCP zurückgesetzt.'}

    raise RuntimeError(f'Zurücksetzen auf {sys_name} nicht verfügbar.')


def _count_blocked_in_text(text: str) -> int:
    if HOSTS_BEGIN not in text or HOSTS_END not in text:
        return 0
    inside, count = False, 0
    for line in text.splitlines():
        s = line.strip()
        if s == HOSTS_BEGIN:
            inside = True
            continue
        if s == HOSTS_END:
            break
        if inside and s.startswith('0.0.0.0 '):
            count += len(s.split()) - 1
    return count


def telemetry_status() -> dict:
    """Check whether the SCHRÖDINGER broker/telemetry block is active in the system hosts file."""
    path = _hosts_path()
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        active = HOSTS_BEGIN in text and HOSTS_END in text
        count = _count_blocked_in_text(text) if active else len(collect_telemetry_domains(fetch_lists=False))
        return {'active': active, 'hosts_path': path, 'domains_count': count}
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
            if sys_name == 'linux' and shutil.which('resolvectl'):
                subprocess.run(['resolvectl', 'flush-caches'], capture_output=True, check=False)
            elif sys_name == 'darwin':
                _run_elevated(['dscacheutil', '-flushcache'])
        elif sys_name == 'windows':
            try:
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write(new_text)
            except PermissionError:
                _run_elevated(['cmd', '/c', f'attrib -R "{path}" & copy /Y "{tmp_path}" "{path}"'])
                proc = _run_elevated(['cmd', '/c', 'copy', '/Y', tmp_path, path])
                if proc.returncode != 0:
                    raise RuntimeError('Hosts-Aktualisierung unter Windows erfordert Administrator-Rechte.')
            subprocess.run(
                ['ipconfig', '/flushdns'], capture_output=True, check=False,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
        else:
            raise RuntimeError(f'Hosts-Schreiben auf {sys_name} nicht unterstützt.')
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def build_hosts_block(domains: list[str] | tuple[str, ...], per_line: int = 1, include_ipv6: bool = False) -> str:
    """Format a hosts block section from a domain list."""
    lines = [HOSTS_BEGIN]
    if per_line > 1:
        for idx in range(0, len(domains), per_line):
            lines.append('0.0.0.0 ' + ' '.join(domains[idx:idx + per_line]))
    else:
        for dom in domains:
            lines.append(f'0.0.0.0 {dom}')
            if include_ipv6:
                lines.append(f':: {dom}')
    lines.append(HOSTS_END)
    return '\n'.join(lines) + '\n'


def apply_telemetry_block(fetch_lists: bool = True, profile: str = 'auto') -> dict:
    """Sinkhole data-broker, AdGuard, HaGeZi & OS telemetry domains in the system hosts file."""
    path = _hosts_path()
    sys_name = _sys()
    chosen = ('balanced' if sys_name == 'windows' else 'maximal') if profile == 'auto' else profile
    limit = 25_000 if chosen == 'balanced' else 120_000
    domains = collect_telemetry_domains(fetch_lists=fetch_lists, max_domains=limit)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8', errors='replace') as fh:
            base = _strip_block(fh.read())
    else:
        base = '127.0.0.1 localhost\n'
    per_line = 9 if sys_name == 'windows' else 1
    include_ipv6 = len(domains) <= 500
    block_text = build_hosts_block(domains, per_line=per_line, include_ipv6=include_ipv6)
    _write_hosts(base + '\n' + block_text)
    return {'active': True, 'profile': chosen, 'domains_blocked': len(domains), 'hosts_path': path}


def reset_telemetry_block() -> dict:
    """Remove only the SCHRÖDINGER telemetry block from the system hosts file."""
    path = _hosts_path()
    if not os.path.exists(path):
        return {'active': False, 'hosts_path': path}
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        new_text = _strip_block(fh.read())
    _write_hosts(new_text)
    return {'active': False, 'hosts_path': path}


def apply_ufw_telemetry_block(max_ips: int = 40) -> dict:
    """Block resolved data-broker & telemetry IPs via UFW outbound rules on Linux."""
    if _sys() != 'linux' or not shutil.which('ufw'):
        raise RuntimeError('UFW ist nur unter Linux mit installiertem ufw verfügbar.')
    import socket
    ips: list[str] = []
    seen: set[str] = set()
    for dom in BROKER_TELEMETRY_DOMAINS:
        if len(ips) >= max_ips:
            break
        try:
            for info in socket.getaddrinfo(dom, None, socket.AF_INET, socket.SOCK_STREAM):
                ip = info[4][0]
                if ip and ip not in seen and not ip.startswith(('127.', '0.', '10.', '192.168.')):
                    seen.add(ip)
                    ips.append(ip)
                    break
        except OSError:
            continue
    if not ips:
        raise RuntimeError('Keine Broker-IPs für UFW-Regeln aufgelöst.')
    script = '; '.join(f'ufw deny out to {ip} comment schroedinger-telemetry' for ip in ips)
    res = _run_elevated(['sh', '-c', script])
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or 'UFW-Regeln fehlgeschlagen')
    return {'active': True, 'backend': 'ufw', 'ips_blocked': len(ips), 'ips': ips}


def reset_ufw_telemetry_block() -> dict:
    """Remove only SCHRÖDINGER UFW telemetry rules on Linux."""
    if _sys() != 'linux' or not shutil.which('ufw'):
        raise RuntimeError('UFW ist nur unter Linux mit installiertem ufw verfügbar.')
    cmd = (
        "ufw status numbered | grep 'schroedinger-telemetry' | "
        "sed -E 's/^\\[ *([0-9]+)\\].*/\\1/' | sort -rn | "
        "xargs -r -I{} sh -c 'yes | ufw delete {}'"
    )
    res = _run_elevated(['sh', '-c', cmd])
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or 'UFW-Reset fehlgeschlagen')
    return {'active': False, 'backend': 'ufw'}
