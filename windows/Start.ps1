param(
    [string]$PagesUrl = 'https://deernn03.github.io/remotedesktop/',
    [switch]$PairBrowser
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
Write-Host 'First run only: enable Tailscale Funnel in a separate PowerShell window.'
Write-Host "  & '$tailscale' funnel --bg --https=8443 http://127.0.0.1:8765"
$hostArguments = @($PagesUrl, $dnsName)
if ($PairBrowser) { $hostArguments += '--pair-browser' }
& $venvPython host.py @hostArguments
if ($LASTEXITCODE -ne 0) { throw 'The desktop host stopped with an error.' }
