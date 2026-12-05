#!/usr/bin/env python3
"""Read-only capability detection; no installation, cloud requests or model inference."""
import json, shutil, sqlite3, sys
from contextlib import closing
from platform_support import detect_platform

def detect():
    ollama=shutil.which('ollama'); hermes=shutil.which('hermes')
    try:
        with closing(sqlite3.connect(':memory:')) as db: db.execute('CREATE VIRTUAL TABLE test USING fts5(value)')
        fts=True
    except sqlite3.Error: fts=False
    return {'platform_capabilities':detect_platform(),'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,'fts5':fts,'ollama_detected':bool(ollama),'local_models':[],'preferred_model_available':None,'local_model_check_error':None,'optional_supervisor_detected':bool(hermes),'mode':'snapshot','optional_local_generation_candidate':None,'note':'Offline check of executables and SQLite. Installed models are not queried.'}
if __name__=='__main__': print(json.dumps(detect(),indent=2))
