"""Use the real Android Activity on a test emulator only; no physical device commands."""
import argparse
import re
import shlex
import subprocess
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
        adb('shell', 'uiautomator', 'dump', '/data/local/tmp/schroedinger-smoke.xml')
        return list(ET.fromstring(adb('shell', 'cat', '/data/local/tmp/schroedinger-smoke.xml')).iter('node'))
    def press(label):
        node = next(n for n in nodes() if n.get('package') == APP and n.get('text', '').casefold() == label.casefold())
        x, y, x1, y1 = map(int, re.findall(r'\d+', node.get('bounds', '')))
        adb('shell', 'input', 'tap', str((x + x1) // 2), str((y + y1) // 2))
    def output():
        return '\n'.join(n.get('text', '') for n in nodes() if n.get('package') == APP)
    start()
    press('Personas erzeugen')
    assert re.search(r'[A-Z][A-Z_\-0-9]+\n\S', output()), 'No generated persona and query in UI'
    press('Privacy Lab starten')
    lab = output()
    assert 'categorical naive Bayes' in lab and re.search(r'"external_requests"\s*:\s*0', lab)
    print('ANDROID_ACTIVITY_SAMPLE_LAB_OK', adb('shell', 'getprop', 'ro.build.version.release').strip(),
          adb('shell', 'getprop', 'ro.product.cpu.abi').strip())
    if a.uninstall:
        assert 'Success' in adb('uninstall', APP)
        assert APP not in adb('shell', 'pm', 'list', 'packages', APP)
        print('ANDROID_EMULATOR_UNINSTALL_OK')


if __name__ == '__main__':
    main()
