#!/usr/bin/env bash
# Clone le dépôt, installe les dépendances, crée le service systemd et configure Nginx.
# Usage : deploy_app.sh <framework> <repo_url> <branch> <name>
set -euo pipefail
FRAMEWORK="$1"; REPO="$2"; BRANCH="$3"; NAME="$4"
APP_DIR="/opt/apps/$NAME"
PORT=8000
# Dépôt introuvable/privé : échouer immédiatement au lieu d'attendre un identifiant
export GIT_TERMINAL_PROMPT=0

log() { echo "[deploy_app] $*"; }

mkdir -p /opt/apps
rm -rf "$APP_DIR"
log "git clone --branch $BRANCH $REPO"
git clone --depth 1 --branch "$BRANCH" "$REPO" "$APP_DIR"
chown -R appuser:appuser "$APP_DIR"
cd "$APP_DIR"

write_service() {  # $1 = commande ExecStart
  cat > "/etc/systemd/system/app-$NAME.service" <<EOF
[Unit]
Description=PaaS app $NAME
After=network.target

[Service]
User=appuser
WorkingDirectory=$APP_DIR
Environment=PORT=$PORT
ExecStart=$1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now "app-$NAME"
  log "service systemd app-$NAME actif"
}

proxy_conf() {
  cat > /etc/nginx/sites-available/app <<EOF
server {
    listen 80 default_server;
    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    }
}
EOF
}

log "installation des dépendances ($FRAMEWORK)"
case "$FRAMEWORK" in
  django|flask)
    sudo -u appuser python3 -m venv venv
    sudo -u appuser ./venv/bin/pip install -q --upgrade pip gunicorn
    [ -f requirements.txt ] && sudo -u appuser ./venv/bin/pip install -q -r requirements.txt
    if [ "$FRAMEWORK" = "django" ]; then
      WSGI=$(find . -maxdepth 2 -name wsgi.py -not -path "./venv/*" | head -1)
      MODULE=$(dirname "$WSGI" | sed 's|^\./||').wsgi:application
      # Accès par l'IP du conteneur : autoriser tous les hôtes (derrière Nginx)
      SETTINGS="$(dirname "$WSGI")/settings.py"
      [ -f "$SETTINGS" ] && printf '\n# Ajouté par la PaaS\nALLOWED_HOSTS = ["*"]\n' >> "$SETTINGS"
      sudo -u appuser ./venv/bin/python manage.py migrate --noinput || true
      sudo -u appuser ./venv/bin/python manage.py collectstatic --noinput || true
    else
      MODULE="${FLASK_MODULE:-app:app}"
    fi
    write_service "$APP_DIR/venv/bin/gunicorn -w 2 -b 127.0.0.1:$PORT $MODULE"
    proxy_conf
    ;;
  nodejs)
    sudo -u appuser npm install --omit=dev
    write_service "/usr/bin/npm start"
    proxy_conf
    ;;
  laravel)
    sudo -u appuser composer install --no-dev --optimize-autoloader --no-interaction
    [ -f .env ] || sudo -u appuser cp .env.example .env
    sudo -u appuser php artisan key:generate --force
    # Base SQLite par défaut (sessions, cache) : la créer et appliquer les migrations
    if grep -q '^DB_CONNECTION=sqlite' .env; then
      sudo -u appuser touch database/database.sqlite
    fi
    sudo -u appuser php artisan migrate --force || true
    chown -R www-data:www-data storage bootstrap/cache database
    PHP_SOCK=$(ls /run/php/php*-fpm.sock | head -1)
    cat > /etc/nginx/sites-available/app <<EOF
server {
    listen 80 default_server;
    root $APP_DIR/public;
    index index.php index.html;
    location / { try_files \$uri \$uri/ /index.php?\$query_string; }
    location ~ \.php\$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:$PHP_SOCK;
    }
}
EOF
    log "service PHP-FPM utilisé"
    ;;
  static)
    ROOT="$APP_DIR"; [ -d "$APP_DIR/public" ] && ROOT="$APP_DIR/public"
    cat > /etc/nginx/sites-available/app <<EOF
server {
    listen 80 default_server;
    root $ROOT;
    index index.html;
    location / { try_files \$uri \$uri/ =404; }
}
EOF
    ;;
esac

ln -sf /etc/nginx/sites-available/app /etc/nginx/sites-enabled/app
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
log "nginx rechargé — application disponible sur le port 80"
