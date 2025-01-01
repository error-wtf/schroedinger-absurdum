"""Vendor-neutral offline DNS setup and optional read-only capability probe."""
import ipaddress
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from shield_hosts import domain_name

DNS_CHOICES = {
    'keep': 'Bestehenden DNS unverändert beibehalten',
    'custom': 'Eigenen DNS / Pi-hole / AdGuard Home / anderen Resolver verwenden',
    'adguard-public': 'Kostenlosen öffentlichen AdGuard DNS verwenden (optional)',
    'adguard-family': 'Öffentlichen AdGuard DNS mit Family Protection wählen (optional)',
    'adguard-home': 'AdGuard Home installieren und einrichten (Anleitung, optional)',
    'skip': 'DNS-Einrichtung überspringen',
}
PROTOCOLS = ('dns', 'dot', 'doh')
PUBLIC_IPS = ('94.140.14.14', '94.140.15.15', '2a10:50c0::ad1:ff', '2a10:50c0::ad2:ff')
PUBLIC_DOT = 'dns.adguard-dns.com'
PUBLIC_DOH = 'https://dns.adguard-dns.com/dns-query'
FAMILY_IPS = ('94.140.14.15', '94.140.15.16', '2a10:50c0::bad1:ff', '2a10:50c0::bad2:ff')
FAMILY_DOT = 'family.adguard-dns.com'
PUBLIC_PROFILES = {
    'adguard-public': (PUBLIC_IPS, PUBLIC_DOT, PUBLIC_DOH),
    'adguard-family': (FAMILY_IPS, FAMILY_DOT, f'https://{FAMILY_DOT}/dns-query'),
}


def _ip(text):
    addr = ipaddress.ip_address(text)
    if addr.is_unspecified or addr.is_multicast:
        raise ValueError('Kein eindeutiger Resolver-Endpunkt')
    if '%' in text and not re.fullmatch(r'[A-Za-z0-9._-]{1,32}', text.rsplit('%', 1)[1]):
        raise ValueError('Ungültiger IPv6-Interface-Scope')
    return str(addr)


def normalize_endpoint(protocol, endpoint):
    if (not endpoint or len(endpoint) > 2048 or any(ord(c) < 33 or ord(c) == 127 for c in endpoint) or
            '\\' in endpoint or '#' in endpoint):
        raise ValueError('Ungültiger DNS-Endpunkt')
    if protocol == 'dot':
        return domain_name(endpoint)
    value = urlsplit(endpoint)
    if (protocol != 'doh' or value.scheme != 'https' or not value.hostname or
            value.username is not None or value.password is not None or not value.path.startswith('/') or
            value.port == 0 or value.netloc.endswith(':') or value.query or '?' in endpoint):
        raise ValueError('DoH benötigt eine HTTPS-URL mit Pfad, ohne Credentials, Query oder Fragment')
    try:
        host = _ip(value.hostname)
        if '%' in host:
            raise ValueError('DoH unterstützt keine IPv6-Zone in der URL')
        if ':' in host:
            host = f'[{host}]'
    except ValueError:
        host = domain_name(value.hostname)
    return urlunsplit(('https', host + (f':{value.port}' if value.port else ''), value.path, '', ''))


def _adapter(platform, protocol):
    if platform == 'android':
        return {'dns': 'Router/WLAN oder externer DNS-Adapter; kein geräteweiter Klartext-DNS-Schalter',
                'dot': 'Android Private DNS ab API 28: manueller Hostname; VPN/MDM zuerst prüfen',
                'doh': 'extern: bestehender DoH-fähiger Client; kein DoH-URL-Eintrag im Standarddialog'}[protocol]
    if platform == 'windows':
        return {'dns': 'Windows DNS-Einstellungen für den ausgewählten Adapter; IPv4 und IPv6 getrennt',
                'dot': 'extern oder nachweislich native Windows-Version; kein automatischer Wechsel',
                'doh': 'Windows-Version, Adapterrichtlinie und DoH-Template prüfen; Klartext-Fallback aus'}[protocol]
    if platform == 'macos':
        return 'macOS Netzwerkeinstellungen pro Dienst' if protocol == 'dns' else (
            'Apple DNS-Settings-Profil oder vorhandener Client; MDM-/VPN-Richtlinien und Reichweite prüfen')
    if platform == 'linux':
        return {'dns': 'bestehender NetworkManager/systemd-resolved/Router; Split-DNS beibehalten',
                'dot': 'systemd-resolved bei passender Konfiguration (TLS strikt) oder vorhandener Resolver',
                'doh': 'vorhandener DoH-Client oder eigener DNS-Server; kein eigener Proxy im Shield'}[protocol]
    return 'keine native Integration für diese Plattform'


def dns_plan(platform, choice='keep', protocol='dns', primary='', secondary='', endpoint=''):
    if choice not in DNS_CHOICES or protocol not in PROTOCOLS:
        raise ValueError('Unbekannte DNS-Auswahl')
    if choice != 'custom' and (primary or secondary or endpoint):
        raise ValueError('Eigene Endpunkte nur unter „Eigenen DNS verwenden“ eingeben')
    servers, uri = [], None
    if choice == 'custom':
        if protocol == 'dns' and (not primary or endpoint):
            raise ValueError('Standard-DNS benötigt eine primäre IP und keine URL')
        if secondary and not primary:
            raise ValueError('Sekundären DNS nur zusätzlich zum primären Resolver angeben')
        if protocol != 'dns':
            uri = normalize_endpoint(protocol, endpoint)
        servers = [_ip(ip) for ip in (primary, secondary) if ip]
        if len(servers) != len(set(servers)):
            raise ValueError('Primärer und sekundärer Resolver sind identisch')
    elif choice in PUBLIC_PROFILES:
        ips, dot, doh = PUBLIC_PROFILES[choice]
        # These are selectable IPs for one explicit probe, never automatic fallbacks.
        servers = list(ips)
        uri = {'dns': None, 'dot': dot, 'doh': doh}[protocol]
    else:
        protocol = None
    if choice == 'adguard-home':
        adapter = 'Nur Anleitung: https://github.com/AdguardTeam/AdGuardHome — keine Installation'
    elif protocol:
        adapter = _adapter(platform, protocol)
    else:
        adapter = 'Keine Aktion. Das System behält DNS, VPN, Router und Split-DNS unverändert.'
    return {'platform': platform, 'choice': choice, 'choices': DNS_CHOICES, 'protocol': protocol,
            'servers': servers, 'endpoint': uri, 'fallback': [], 'adapter': adapter,
            'system_changed': False, 'network_contacted': False, 'persona_requires_dns': False,
            'provider_notice': (
                'Der unabhängige Drittanbieter AdGuard verarbeitet die an ihn gesendeten DNS-Anfragen. '
                'Öffentlicher AdGuard DNS übernimmt keine lokalen Shield-Listen.' + (
                    ' Family Protection aktiviert zusätzlich Inhaltsfilter und ggf. Safe Search.'
                    if choice == 'adguard-family' else '')) if choice in PUBLIC_PROFILES else (
                'Der von dir ausgewählte Resolver verarbeitet die an ihn gesendeten DNS-Anfragen.' if protocol else None),
            'checks_before_change': ('Bisherige Adapter-/VPN- und Split-DNS-Einstellungen sichern; den gewählten '
                                     'Resolver und private Namen getrennt testen; OS-Einwilligung einholen. '
                                     'Wiederherstellung in derselben nativen Oberfläche.') if protocol else None}


def linux_resolvers(path=Path('/etc/resolv.conf')):
    with path.open(encoding='ascii', errors='replace') as stream:
        text = stream.read(65_537)
    if len(text) > 65_536:
        raise ValueError('resolv.conf zu groß')
    return [fields[1] for line in text.splitlines() if (fields := line.split()) and
            fields[0] == 'nameserver' and len(fields) >= 2]


def detect_current_dns(platform):
    """Advisory: visible local resolver IPs, not an inventory of hidden fallback/split policy."""
    addresses = []
    method = 'not-available'
    try:
        if platform == 'linux':
            method = 'resolv.conf (may be a stub)'
            values = linux_resolvers()
        elif platform == 'macos':
            method = 'scutil --dns'
            result = subprocess.run(['/usr/sbin/scutil', '--dns'], timeout=5, capture_output=True,
                                    text=True, check=True)
            values = re.findall(r'nameserver\[\d+\]\s*:\s*(\S+)', result.stdout)
        elif platform == 'windows':
            method = 'Get-DnsClientServerAddress'
            root = Path(os.environ.get('SystemRoot', ''))
            if not root.is_absolute():
                raise ValueError('SystemRoot nicht verfügbar')
            ps = root / 'System32/WindowsPowerShell/v1.0/powershell.exe'
            result = subprocess.run([str(ps), '-NoProfile', '-NonInteractive', '-Command',
                                     'Get-DnsClientServerAddress | ForEach-Object { $_.ServerAddresses }'],
                                    timeout=5, capture_output=True, text=True, check=True)
            values = result.stdout.split()
        else:
            values = []
        for entry in values:
            try:
                value = _ip(entry)
                if value not in addresses:
                    addresses.append(value)
            except ValueError:
                continue
    except (OSError, ValueError, subprocess.SubprocessError):
        return {'method': method, 'status': 'unavailable', 'resolver_ips': [], 'changed': False}
    return {'method': method, 'status': 'read' if addresses else 'unavailable', 'resolver_ips': addresses,
            'changed': False, 'scope': 'local view only; not VPN, router, split DNS or app DoH proof'}
