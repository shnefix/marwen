# Copie la clé publique du PaaS sur le serveur Proxmox (demande le mot de passe root une seule fois).
$key = Get-Content "$env:USERPROFILE\.ssh\paas_ed25519.pub"
$key | ssh -o StrictHostKeyChecking=accept-new root@192.168.174.10 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && echo 'Cle installee OK'"
