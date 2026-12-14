#!/usr/bin/env python3
"""Fetch USD/IRR (free market) and USDT/IRT rates and send them to Telegram.

Usage:
    python bot.py             # fetch rates and send to Telegram
    python bot.py --dry-run   # print the message without sending
    python bot.py --setup     # discover CHAT_ID from the latest message to the bot

Requires only the Python standard library.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENV_FILE = BASE / ".env"
STATE_FILE = BASE / "state.json"
LOG_FILE = BASE / "bot.log"

TGJU_URL = "https://call1.tgju.org/ajax.json"
EXIR_URL = "https://api.exir.io/v2/ticker?symbol=usdt-irt"
TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"
TIMEOUT = 25


# --------------------------------------------------------------------------- helpers

def configure_stdio() -> None:
    """Make emoji-safe output on Windows consoles (cp1252 etc.)."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    if sys.stdout is not None:  # pythonw has no stdout
        try:
            print(line)
        except Exception:
            pass
    try:
        with LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    if ENV_FILE.exists():
        for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip('"').strip("'")
    # Real environment variables win over .env
    for key in ("BOT_TOKEN", "CHAT_ID", "HTTP_PROXY", "HTTPS_PROXY"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    # urllib picks proxies up from the environment
    for key in ("HTTP_PROXY", "HTTPS_PROXY"):
        if env.get(key):
            os.environ[key] = env[key]
    return env


def http_get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 telegram-rate-bot"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def to_int(value) -> int:
    return int(str(value).replace(",", "").strip())


# --------------------------------------------------------------------------- message

MDV2_SPECIALS = "_*[]()~`>#+-=|{}.!\\"

def md(text: str) -> str:
    """Escape text for Telegram MarkdownV2."""
    return "".join("\\" + ch if ch in MDV2_SPECIALS else ch for ch in text)


def _arrow(change: int) -> str:
    if change > 0:
        return "▲"
    if change < 0:
        return "▼"
    return "▬"


# --------------------------------------------------------------------------- sources

def fetch_dollar() -> dict:
    """Free-market USD price in rial from TGJU (what people actually trade at)."""
    data = http_get_json(TGJU_URL)
    current = data.get("current", {})
    for key in ("price_dollar_rl", "price_dollar_dt"):
        item = current.get(key)
        if not item or not item.get("p"):
            continue
        return {
            "name": "USD",
            "toman": to_int(item["p"]) // 10,       # rial -> toman
            "day_change": to_int(item.get("d") or 0) // 10,
            "day_percent": float(item.get("dp") or 0),
            "source": "TGJU",
        }
    raise ValueError("TGJU response has no dollar price")


def fetch_tether() -> dict:
    """USDT price in toman from Exir (TGJU's own USDT quote is stale)."""
    data = http_get_json(EXIR_URL)
    last = float(data["last"])
    open_price = float(data.get("open") or 0)
    change = int(round(last - open_price)) if open_price else 0
    percent = round(change / open_price * 100, 2) if open_price else 0.0
    return {
        "name": "USDT",
        "toman": int(round(last)),
        "day_change": change,
        "day_percent": percent,
        "source": "Exir",
    }


# --------------------------------------------------------------------------- state / message

def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def build_message(rows: list[dict], state: dict) -> str:
    lines = [f"*RATE BOARD*  🕒 {md(f'{datetime.now():%H:%M}')}"]
    for row in rows:
        icon = "💵" if row["name"] == "USD" else "🪙"
        day = row["day_change"]
        sign = "+" if day >= 0 else "-"
        price = f"{row['toman']:,}"
        change = f"{sign}{abs(day):,} ({row['day_percent']:+.2f}%)"
        lines.append("")
        lines.append(f"{icon} *{md(row['name'])}*")
        lines.append(f"*{md(price)}* toman")
        lines.append(f"_{_arrow(day)} {md(change)} today_")
    deltas = []
    for row in rows:
        previous = state.get(row["name"])
        if isinstance(previous, int) and previous > 0:
            delta = row["toman"] - previous
            deltas.append(f"{row['name']} {delta:+,}")
    if deltas:
        lines.append("")
        lines.append(f"_{md('since last')}_  " + md(" · ".join(deltas)))
    return "\n".join(lines)


# --------------------------------------------------------------------------- telegram

def send_telegram(env: dict, text: str) -> None:
    token = env.get("BOT_TOKEN", "")
    chat_id = env.get("CHAT_ID", "")
    if not token or not chat_id:
        raise SystemExit("BOT_TOKEN and CHAT_ID are not set - fill them in .env (see .env.example)")
    url = TELEGRAM_API.format(token=token, method="sendMessage")
    payload = json.dumps(
        {"chat_id": chat_id, "text": text, "parse_mode": "MarkdownV2", "disable_web_page_preview": True}
    ).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                raise RuntimeError(f"Telegram responded: {data}")
            return
        except (urllib.error.URLError, OSError, ValueError, RuntimeError) as exc:
            detail = ""
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    detail = exc.read().decode("utf-8", "replace")
                except Exception:
                    pass
            last_error = RuntimeError(f"{exc} {detail}".strip())
            log(f"WARN telegram attempt {attempt}/3 failed: {last_error}")
            if attempt < 3:
                time.sleep(5 * attempt)
    raise RuntimeError(f"could not send Telegram message: {last_error}")


def setup_chat_id(env: dict) -> int:
    token = env.get("BOT_TOKEN", "")
    if not token:
        print("Add BOT_TOKEN=... to .env first (from @BotFather).")
        return 1
    url = TELEGRAM_API.format(token=token, method="getUpdates")
    with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    chat_ids: list[int] = []
    for update in data.get("result", []):
        message = update.get("message") or update.get("channel_post") or {}
        chat = message.get("chat") or {}
        if chat.get("id") is not None and chat["id"] not in chat_ids:
            chat_ids.append(chat["id"])
    if not chat_ids:
        print("No messages found. Open your bot in Telegram, send it any message, then run --setup again.")
        return 1
    print("Chat ids found:", ", ".join(map(str, chat_ids)))
    print("Put the one you want into .env as CHAT_ID=<id>")
    return 0


# --------------------------------------------------------------------------- main

def main() -> int:
    configure_stdio()
    env = load_env()
    if "--setup" in sys.argv:
        return setup_chat_id(env)

    rows: list[dict] = []
    failed: list[str] = []
    for fetcher in (fetch_dollar, fetch_tether):
        try:
            rows.append(fetcher())
        except Exception as exc:  # one dead source must not kill the message
            failed.append(fetcher.__name__.removeprefix("fetch_"))
            log(f"WARN {fetcher.__name__} failed: {exc}")

    if not rows:
        log("ERROR no rate source available")
        return 1

    state = load_state()
    message = build_message(rows, state)
    if failed:
        message += "\n⚠️ unavailable right now: " + ", ".join(failed)

    if "--dry-run" in sys.argv:
        print(message)
        return 0

    send_telegram(env, message)
    save_state({**state, **{row["name"]: row["toman"] for row in rows}})
    log("sent: " + message.replace("\n", " | "))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        log(f"ERROR {exc}")
        sys.exit(1)
