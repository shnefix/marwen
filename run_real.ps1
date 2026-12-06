# Lance la plateforme en mode RÉEL (Proxmox) ; la config est dans .env
param([int]$Port = 5000)
Set-Location $PSScriptRoot

# Vérification : la VM Proxmox (VMware « PVE-Auto ») doit être démarrée
$endpoint = (Select-String -Path .env -Pattern '^PROXMOX_ENDPOINT=(.+)$').Matches[0].Groups[1].Value
$pveHost = ([uri]$endpoint).Host
Write-Host "Vérification de Proxmox ($($pveHost):8006)..."
if (-not (Test-NetConnection $pveHost -Port 8006 -InformationLevel Quiet -WarningAction SilentlyContinue)) {
    Write-Host "Proxmox injoignable. Démarrez la VM 'PVE-Auto' dans VMware, attendez ~1 min, puis relancez." -ForegroundColor Red
    exit 1
}
Write-Host "Proxmox OK." -ForegroundColor Green

$env:PORT = "$Port"
$env:PAAS_DEMO = "0"
if (-not (Test-Path .venv)) { python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt }
Write-Host "Ouvrir http://localhost:$Port"
.\.venv\Scripts\python app.py
