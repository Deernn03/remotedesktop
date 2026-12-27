param(
    [string]$PagesOrigin = 'https://deernn03.github.io'
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) { throw 'Run Setup.ps1 first.' }

$tailscaleCommand = Get-Command tailscale.exe -ErrorAction SilentlyContinue
$tailscale = if ($tailscaleCommand) { $tailscaleCommand.Source } else { Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe' }
$statusJson = & $tailscale status --json
if ($LASTEXITCODE -ne 0) { throw 'Could not read Tailscale status.' }
$status = $statusJson | ConvertFrom-Json
if ($status.BackendState -ne 'Running' -or -not $status.Self.DNSName) {
    throw 'Sign in to Tailscale and enable MagicDNS in your tailnet.'
}

$dnsName = $status.Self.DNSName.TrimEnd('.')
Write-Host "PC address: https://$dnsName"
Write-Host 'In a separate terminal, enable the private route (one time):'
Write-Host '  tailscale serve --bg --set-path=/desktop http://127.0.0.1:8765'
Write-Host 'Press Ctrl+C here to stop sharing.'
& $venvPython host.py $PagesOrigin
if ($LASTEXITCODE -ne 0) { throw 'The desktop host stopped with an error.' }
