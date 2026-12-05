"""Use the real Android Activity on a test emulator only; no physical device commands."""
import argparse
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET

APP = 'wtf.error.schroedinger'
FIXTURE = 'files/data/custom_personas/APKLIFECYCLE_PAPIERFUCHS'
FIXTURE_DOCS = {
    'bio.md': '# APKLIFECYCLE_PAPIERFUCHS\n\nEine fiktive Figur sammelt und faltet Papierreste.\n',
    'stories.md': '# Stories\n\nDie fiktive Figur faltet einen Papierstern aus einem Faltblatt.\n',
    'queries.md': '# Queries\n\n- Papiersterne aus alten Faltblaettern basteln\n',
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('serial')
    p.add_argument('--apk')
    p.add_argument('--baseline-apk', help='Install a real older development APK before testing an upgrade')
    p.add_argument('--uninstall', action='store_true')
    p.add_argument('--shield', action='store_true', help='Exercise Android DNS setup previews without changing settings')
    a = p.parse_args()
    if a.baseline_apk and not a.apk:
        p.error('--baseline-apk requires a candidate --apk')
    assert re.fullmatch(r'emulator-\d+', a.serial), 'Never run against a physical device'
    command = ['adb', '-s', a.serial]
    def adb(*args):
        return subprocess.check_output([*command, *args], text=True, timeout=55)
    def start():
        result = adb('shell', 'am', 'start', '-W', '-n', APP + '/.MainActivity')
        assert 'Status: ok' in result, result
    def version_code():
        match = re.search(r'\bversionCode=(\d+)', adb('shell', 'dumpsys', 'package', APP))
        assert match, 'No installed version code'
        return int(match.group(1))
    assert adb('shell', 'getprop', 'ro.kernel.qemu').strip() == '1'
    assert adb('shell', 'getprop', 'sys.boot_completed').strip() == '1'
    previous = None
    if a.baseline_apk:
        assert 'Success' in adb('install', '-r', a.baseline_apk)
        previous = version_code()
        start()
        # The previous Activity has no Studio. Seed one synthetic valid record
        # in its app-private data, never in the upgrade APK or system storage.
        for name, body in FIXTURE_DOCS.items():
            target = f'{FIXTURE}/{name}'
            remote = f'umask 077; mkdir -p {FIXTURE} && test ! -e {target} && cat > {target}'
            subprocess.run([*command, 'shell', '-T', f'run-as {APP} sh -c {shlex.quote(remote)}'],
                           input=body.encode(), timeout=20, check=True)
            assert adb('exec-out', 'run-as', APP, 'cat', target) == body
    if a.apk:
        assert 'Success' in adb('install', '-r', a.apk)
    if previous is not None:
        current = version_code()
        assert current > previous, f'Not an upgrade ({previous} -> {current})'
        for name, body in FIXTURE_DOCS.items():
            assert adb('exec-out', 'run-as', APP, 'cat', f'{FIXTURE}/{name}') == body
        print('ANDROID_UPGRADE_TEST_PERSONA_BYTES_PRESERVED', previous, current)
    def nodes():
        path = '/data/local/tmp/schroedinger-smoke.xml'
        report = adb('shell', 'uiautomator', 'dump', path)
        if not report.strip().endswith('dumped to: ' + path):
            raise ValueError(f'No fresh UI hierarchy: {report.strip()}')
        return list(ET.fromstring(adb('exec-out', 'cat', path)).iter('node'))
    def press(label):
        node = next(n for n in nodes() if n.get('package') == APP and n.get('text', '').casefold() == label.casefold())
        assert node.get('enabled') == 'true', f'{label} is disabled'
        x, y, x1, y1 = map(int, re.findall(r'\d+', node.get('bounds', '')))
        adb('shell', 'input', 'tap', str((x + x1) // 2), str((y + y1) // 2))
    def wait_output(label, ready):
        # An idle UI frame is not completion of MainActivity's background worker.
        deadline, last = time.monotonic() + 100, ''
        while time.monotonic() < deadline:
            try:
                current = nodes()
            except ValueError as error:
                last = str(error)
                continue
            last = '\n'.join(n.get('text', '') for n in current if n.get('package') == APP)
            if 'Vorgang fehlgeschlagen:' in last:
                raise AssertionError(f'{label} failed: {last[-600:]}')
            if ready(last):
                return
        raise AssertionError(f'{label} did not complete; last UI output: {last[-600:]}')
    start()
    press('Personas erzeugen')
    wait_output('Sample', lambda text: re.search(r'[A-Z][A-Z_\-0-9]+\n\S', text))
    press('Privacy Lab starten')
    wait_output('Privacy Lab', lambda text: 'categorical naive Bayes' in text and
                re.search(r'"external_requests"\s*:\s*0', text))
    print('ANDROID_ACTIVITY_SAMPLE_LAB_OK', adb('shell', 'getprop', 'ro.build.version.release').strip(),
          adb('shell', 'getprop', 'ro.product.cpu.abi').strip())
    if a.shield:
        fields = ('private_dns_mode', 'private_dns_specifier')
        previous_dns = tuple(adb('shell', 'settings', 'get', 'global', field).strip() for field in fields)
        press('Privacy Center / DNS Setup')
        choices = ('Bestehenden DNS unverändert beibehalten', 'Eigenen DNS / Pi-hole / AdGuard Home verwenden',
                   'Kostenlosen öffentlichen AdGuard DNS verwenden', 'AdGuard Home einrichten (Anleitung)',
                   'DNS-Einrichtung überspringen')
        menu = nodes()
        assert set(choices) <= {n.get('text') for n in menu if n.get('package') == APP}
        assert any(n.get('text') == choices[0] and n.get('checked') == 'true' for n in menu)
        press(choices[0])
        wait_output('Keep DNS', lambda text: 'keine DNS- oder VPN-Änderung' in text and 'Resolver: —' in text)
        press('Privacy Center / DNS Setup')
        press(choices[1])
        press('Primäre IPv4/IPv6-Adresse')
        adb('shell', 'input', 'text', '192.0.2.14')
        press('Sekundäre IPv4/IPv6-Adresse')
        adb('shell', 'input', 'text', '2001:db8::14')
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        press('Entwurf erzeugen')
        wait_output('Custom DNS', lambda text: '192.0.2.14, 2001:db8::14' in text and
                    'keine DNS- oder VPN-Änderung' in text)
        press('Privacy Center / DNS Setup')
        press('AdGuard Family Protection (optional)')
        wait_output('Family preview', lambda text: 'Android Private DNS' in text and
                    'family.adguard-dns.com' in text and 'hostname kopieren' in text.casefold() and
                    'netzwerkeinstellungen öffnen' in text.casefold())
        press('Schließen')
        assert previous_dns == tuple(adb('shell', 'settings', 'get', 'global', field).strip() for field in fields)
        print('ANDROID_DNS_KEEP_CUSTOM_FAMILY_NO_CONFIGURATION_CHANGE_OK')
    if a.uninstall:
        assert 'Success' in adb('uninstall', APP)
        assert APP not in adb('shell', 'pm', 'list', 'packages', APP)
        print('ANDROID_EMULATOR_UNINSTALL_OK')


if __name__ == '__main__':
    main()
