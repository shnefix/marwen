#!/usr/bin/env bash
# Installe Nginx et l'environnement d'exécution du framework choisi.
# Usage : install_framework.sh <django|flask|nodejs|laravel|static>
set -euo pipefail
FRAMEWORK="$1"
export DEBIAN_FRONTEND=noninteractive

log() { echo "[install_framework] $*"; }

# Attendre la fin de cloud-init (VM) pour éviter les verrous apt
command -v cloud-init >/dev/null && cloud-init status --wait >/dev/null 2>&1 || true

log "apt-get update"
apt-get update -y -q
log "installation de nginx git curl"
apt-get install -y -q nginx git curl ca-certificates

case "$FRAMEWORK" in
  django|flask)
    log "runtime : python3 python3-venv python3-pip"
    apt-get install -y -q python3 python3-venv python3-pip
    ;;
  nodejs)
    log "runtime : nodejs 20.x"
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y -q nodejs
    ;;
  laravel)
    log "runtime : php-fpm composer"
    apt-get install -y -q php-fpm php-cli php-mbstring php-xml php-curl php-zip php-sqlite3 unzip
    curl -fsSL https://getcomposer.org/installer | php -- --install-dir=/usr/local/bin --filename=composer
    ;;
  static)
    log "runtime : aucun (nginx seul)"
    ;;
  *)
    echo "Framework inconnu : $FRAMEWORK" >&2; exit 1 ;;
esac

# Utilisateur non privilégié pour exécuter l'application
id -u appuser >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin appuser
systemctl enable --now nginx
log "terminé"
