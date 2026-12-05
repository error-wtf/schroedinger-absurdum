$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 -X utf8 engine.py @args }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { & python -X utf8 engine.py @args }
    else { throw 'Python 3 installieren.' }
    $code = $LASTEXITCODE
} finally { Pop-Location }
exit $code
