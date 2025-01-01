# All options are forwarded to the isolated Python installer.
$ErrorActionPreference = 'Stop'
if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 (Join-Path $PSScriptRoot 'install.py') @args }
else { & python (Join-Path $PSScriptRoot 'install.py') @args }
exit $LASTEXITCODE
