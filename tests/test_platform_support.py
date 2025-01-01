import unittest
from unittest.mock import patch
from platform_support import detect_platform
class PlatformTests(unittest.TestCase):
    def test_platform_names(self):
        for osname,expected in [('Windows','windows'),('Darwin','macos'),('Linux','linux')]:
            with patch('platform_support.platform.system',return_value=osname),patch.dict('os.environ',{},clear=True):
                self.assertEqual(detect_platform()['platform'],expected)
    def test_termux(self):
        with patch.dict('os.environ',{'TERMUX_VERSION':'test'},clear=True):
            self.assertEqual(detect_platform()['platform'],'android')
            self.assertFalse(detect_platform()['background_guaranteed'])
