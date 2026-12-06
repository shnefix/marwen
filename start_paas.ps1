# Lance la plateforme en mode réel. Le jeton Proxmox est lu depuis un fichier hors du projet
# et passé à Terraform UNIQUEMENT par variable d'environnement (jamais écrit dans les tfvars).
$tokenFile = Join-Path $env:USERPROFILE ".paas\proxmox_token"
if (-not (Test-Path $tokenFile)) { Write-Error "Jeton introuvable : $tokenFile"; exit 1 }
$env:TF_VAR_proxmox_api_token = (Get-Content $tokenFile -Raw).Trim()
$env:PAAS_DEMO = "0"
Set-Location $PSScriptRoot
python app.py
