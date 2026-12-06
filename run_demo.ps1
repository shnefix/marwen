# Lance la plateforme en mode DEMO (sans Proxmox) sur http://localhost:5000
param([int]$Port = 5000)
$env:PORT = "$Port"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt }
$env:PAAS_DEMO = "1"
.\.venv\Scripts\python app.py
