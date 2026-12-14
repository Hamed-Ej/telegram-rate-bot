#!/usr/bin/env bash
# Idempotent setup for the Telegram rate bot on a Freestyle VM.
# Assumes bot files were already copied to /srv/rate-bot (see deploy.ps1).
set -euo pipefail

APP_DIR=${APP_DIR:-/srv/rate-bot}
APP_USER=${APP_USER:-ratebot}

log() { printf '\n==> %s\n' "$*"; }

log "Packages"
export DEBIAN_FRONTEND=noninteractive
if ! command -v python3 >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq python3 ca-certificates
fi
python3 -c 'import sys; assert sys.version_info >= (3, 9)' || {
  echo "python3 >= 3.9 required"; exit 1
}

log "Service user"
id -u "$APP_USER" >/dev/null 2>&1 || \
  useradd --system --no-create-home --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"

log "Layout"
mkdir -p "$APP_DIR"
[ -f "$APP_DIR/.env" ] || { echo "missing $APP_DIR/.env (BOT_TOKEN/CHAT_ID)"; exit 1; }
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 700 "$APP_DIR"
chmod 600 "$APP_DIR/.env"
chmod 755 "$APP_DIR/bot.py"

log "Units"
install -m 0644 "$APP_DIR/deploy/rate-bot.service" /etc/systemd/system/rate-bot.service
install -m 0644 "$APP_DIR/deploy/rate-bot.timer"   /etc/systemd/system/rate-bot.timer
systemctl daemon-reload
systemctl enable rate-bot.timer >/dev/null

log "Verify runtime as $APP_USER (dry run, no Telegram send)"
runuser -u "$APP_USER" -- env -i PATH=/usr/bin:/bin HOME=/tmp \
  python3 "$APP_DIR/bot.py" --dry-run >/tmp/rate-bot-dryrun.txt
if ! grep -q 'RATE BOARD' /tmp/rate-bot-dryrun.txt; then
  echo "dry run produced no message:"; cat /tmp/rate-bot-dryrun.txt; exit 1
fi
printf '%s\n' "$(head -c 400 /tmp/rate-bot-dryrun.txt)"

log "First real run"
systemctl start rate-bot.service || {
  journalctl -u rate-bot -n 50 --no-pager; exit 1
}
journalctl -u rate-bot -n 5 --no-pager | tail -n 5

log "Timer"
systemctl start rate-bot.timer
systemctl --no-pager --no-legend list-timers rate-bot.timer
log "ok: rate-bot installed"
