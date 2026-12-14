# Telegram rate bot

Posts the Iranian free-market dollar rate (USD → toman) and the tether price
(USDT → toman) to a Telegram chat, once an hour.

Standard library only — no dependencies, no virtualenv, nothing to install.

```
💵 USD
286,210 toman
▲ +2,290 (+0.80%) today

🪙 USDT
290,000 toman
▼ -5,724 (-1.94%) today

since last  USD +100 · USDT -349
```

## Where the numbers come from

| Pair | Source | Endpoint |
| --- | --- | --- |
| USD free market (rial) | TGJU | `https://call1.tgju.org/ajax.json` |
| USDT (toman) | Exir | `https://api.exir.io/v2/ticker?symbol=usdt-irt` |

TGJU quotes rial, so it is divided by 10 to show toman. TGJU's own USDT quote is
stale, which is why the tether leg comes from Exir instead.

If one source is down the message still goes out with the other leg plus an
`⚠️ unavailable right now:` line — a dead API never blocks the post.

## Setup

1. Talk to **@BotFather** in Telegram, create a bot, copy the token.
2. Copy `.env.example` to `.env` and fill it in:

   ```
   BOT_TOKEN=123456:ABC...
   ```

3. Send any message to your bot in Telegram, then discover your chat id:

   ```
   python bot.py --setup
   ```

   Put the printed id into `.env`:

   ```
   CHAT_ID=123456789
   ```

If Telegram is blocked on your network, add a proxy to `.env`:

```
HTTPS_PROXY=http://127.0.0.1:8080
```

## Usage

```bash
python bot.py             # fetch rates and send to Telegram
python bot.py --dry-run   # print the message, do not send
python bot.py --setup     # discover CHAT_ID from recent bot messages
```

On Windows you can also double-click `run.bat`.

Exit codes: `0` sent (or dry-run ok), `1` no source available / send failed,
`130` interrupted.

## Deployment

The hourly send runs on a **Freestyle VM** (Ubuntu 24.04) as a systemd timer,
not on a desktop. Layout on the box:

```
/srv/rate-bot/               code, owned by the `ratebot` service user
/srv/rate-bot/.env           BOT_TOKEN + CHAT_ID, mode 600
/srv/rate-bot/state.json     last prices, drives the "since last" line
/srv/rate-bot/bot.log        per-run log
```

- `rate-bot.service` — `oneshot` unit, unprivileged user, hardened
  (`ProtectSystem=strict`, `NoNewPrivileges`, `PrivateTmp`,
  `ReadWritePaths=/srv/rate-bot` only)
- `rate-bot.timer` — hourly, `Persistent=true` so a run missed while the VM was
  down fires on boot

Deploy or redeploy from the repo root:

```powershell
pwsh -File deploy\deploy.ps1
```

That stages `bot.py`, `.env`, `state.json` and the unit files, uploads them,
then runs `deploy/setup.sh`, which is idempotent: it creates the user, fixes
ownership and permissions, installs the units, dry-runs the bot, does one real
send as a smoke test, and starts the timer.

Operate it on the VM:

```bash
systemctl list-timers rate-bot.timer        # when it next fires
systemctl start rate-bot.service            # send now
journalctl -u rate-bot -n 50 --no-pager     # recent runs
systemctl status rate-bot.timer             # enabled / active
```

### Windows Task Scheduler

The original local job (`schtasks /TN "Telegram Rate Bot"`) is **disabled** now
that the VM owns the schedule. Leave it disabled or you get two posts an hour.

```powershell
schtasks /Query  /TN "Telegram Rate Bot" /FO LIST
schtasks /Delete /TN "Telegram Rate Bot" /F     # remove it entirely
```

## Files

| Path | Purpose |
| --- | --- |
| `bot.py` | the whole bot: fetch, format, send |
| `.env` | `BOT_TOKEN`, `CHAT_ID`, optional proxy — never committed |
| `state.json` | last sent prices, for the delta line |
| `bot.log` | append-only run log |
| `deploy/rate-bot.service` | systemd oneshot unit |
| `deploy/rate-bot.timer` | hourly timer |
| `deploy/setup.sh` | idempotent provisioning on the VM |
| `deploy/deploy.ps1` | one-command upload + setup from Windows |
| `make_profile.ps1` | draws a 512×512 profile picture (optional) |

## Troubleshooting

- **`BOT_TOKEN and CHAT_ID are not set`** — `.env` missing or empty next to
  `bot.py`; the service reads `/srv/rate-bot/.env`.
- **`unavailable right now: dollar`** — TGJU timed out. The USDT leg still
  posts; usually resolves on the next hour.
- **Telegram `401 Unauthorized`** — token revoked; get a new one from BotFather.
- **Telegram `400 chat not found`** — you never sent the bot a message, or
  `CHAT_ID` is wrong; rerun `python bot.py --setup`.
- **Nothing posts on the VM** — `systemctl status rate-bot.timer`, then
  `journalctl -u rate-bot -n 50 --no-pager`.
