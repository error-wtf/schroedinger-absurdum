"""Use the real Android Activity on a test emulator only; no physical device commands."""
import argparse
import re
import subprocess
import xml.etree.ElementTree as ET

APP = 'wtf.error.schroedinger'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('serial')
    p.add_argument('--apk')
    p.add_argument('--uninstall', action='store_true')
    a = p.parse_args()
    assert re.fullmatch(r'emulator-\d+', a.serial), 'Never run against a physical device'
    def adb(*args):
        return subprocess.check_output(['adb', '-s', a.serial, *args], text=True, timeout=55)
    assert adb('shell', 'getprop', 'ro.kernel.qemu').strip() == '1'
    assert adb('shell', 'getprop', 'sys.boot_completed').strip() == '1'
    if a.apk:
        assert 'Success' in adb('install', '-r', a.apk)
    def nodes():
        adb('shell', 'uiautomator', 'dump', '/data/local/tmp/schroedinger-smoke.xml')
        return list(ET.fromstring(adb('shell', 'cat', '/data/local/tmp/schroedinger-smoke.xml')).iter('node'))
    def press(label):
        node = next(n for n in nodes() if n.get('package') == APP and n.get('text', '').casefold() == label.casefold())
        x, y, x1, y1 = map(int, re.findall(r'\d+', node.get('bounds', '')))
        adb('shell', 'input', 'tap', str((x + x1) // 2), str((y + y1) // 2))
    def output():
        return '\n'.join(n.get('text', '') for n in nodes() if n.get('package') == APP)
    start = adb('shell', 'am', 'start', '-W', '-n', APP + '/.MainActivity')
    assert 'Status: ok' in start, start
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
