param(
    [string]$PagesUrl = 'https://deernn03.github.io/remotedesktop/'
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if (-not $pythonLauncher) {
    throw 'Install Python 3.12 from https://www.python.org/downloads/windows/ with the py launcher enabled.'
}
if (-not (Get-Command tailscale.exe -ErrorAction SilentlyContinue)) {
    $installed = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
    if (-not (Test-Path -LiteralPath $installed)) {
        throw 'Install Tailscale from https://tailscale.com/download/windows and sign in.'
    }
}

$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    & $pythonLauncher.Source -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create a Python 3.12 environment.' }
}

& $venvPython -m pip install --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

& (Join-Path $PSScriptRoot 'Start.ps1') -PagesUrl $PagesUrl -PairBrowser
