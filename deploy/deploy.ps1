# One-command deploy of the Telegram rate bot to the Freestyle VM.
# Run from the repo root:  pwsh -File deploy\deploy.ps1
$ErrorActionPreference = 'Stop'
$VM = if ($env:VM_SLUG) { $env:VM_SLUG } else { 'portfolio' }
$Remote = '/srv/rate-bot'

Set-Location -Path (Split-Path -Parent $PSScriptRoot)

Write-Host "==> staging files locally"
New-Item -ItemType Directory -Force -Path .\deploy\stage | Out-Null
Copy-Item .\bot.py, .\.env -Destination .\deploy\stage\ -Force
if (Test-Path .\state.json) { Copy-Item .\state.json -Destination .\deploy\stage\ -Force }
New-Item -ItemType Directory -Force -Path .\deploy\stage\deploy | Out-Null
Copy-Item .\deploy\rate-bot.service, .\deploy\rate-bot.timer, .\deploy\setup.sh -Destination .\deploy\stage\deploy\ -Force

Write-Host "==> uploading to ${VM}:${Remote}"
# /root/run.sh is the quoting wrapper required by `freestyle vm exec` (see the
# freestyle-vm skill §2): dash-prefixed args after -- get eaten by the CLI.
freestyle vm scp .\deploy\run.sh "${VM}:/root/run.sh"
freestyle vm exec $VM --linux-user root -- bash /root/run.sh "mkdir -p $Remote"
freestyle vm scp .\deploy\stage\bot.py   "${VM}:${Remote}/bot.py"
freestyle vm scp .\deploy\stage\.env     "${VM}:${Remote}/.env"
freestyle vm scp .\deploy\stage\deploy    "${VM}:${Remote}/deploy"
if (Test-Path .\deploy\stage\state.json) {
  freestyle vm scp .\deploy\stage\state.json "${VM}:${Remote}/state.json"
}

# Local-only artifacts stay out of the repo
Remove-Item -Recurse -Force .\deploy\stage

Write-Host "==> running setup.sh"
freestyle vm exec $VM --linux-user root -- bash /root/run.sh 'bash /srv/rate-bot/deploy/setup.sh'
