"""Local, read-only platform capability report."""
import os, sys, platform, shutil, json
from pathlib import Path

def detect_platform():
    android = bool(os.environ.get('TERMUX_VERSION') or hasattr(sys, 'getandroidapilevel') or 'com.termux' in os.environ.get('PREFIX',''))
    name = 'android' if android else {'Windows':'windows','Darwin':'macos','Linux':'linux'}.get(platform.system(),'unsupported')
    return {'platform': name, 'architecture':platform.machine(), 'python':sys.version.split()[0], 'python_supported':sys.version_info >= (3,9), 'snapshot_supported':name!='unsupported' and sys.version_info >= (3,9), 'scheduler_candidate':{'linux':'systemd user timer or cron','windows':'Task Scheduler','macos':'launchd','android':'foreground Termux session'}.get(name), 'browser_opener':shutil.which('termux-open-url') if android else 'webbrowser', 'background_guaranteed':False, 'ollama_executable':bool(shutil.which('ollama')), 'optional_supervisor_executable':bool(shutil.which('hermes'))}

if __name__=='__main__': print(json.dumps(detect_platform(),indent=2))
