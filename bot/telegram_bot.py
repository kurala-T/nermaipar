"""Telegram bot. Free. Needs a token from @BotFather."""

import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from check import (
    check_claim,
    format_reply,
    is_assistant_request,
    is_small_talk,
    is_training_request,
)
from messages import DEMO, HELP_TRIGGERS, START

IST = timezone(timedelta(hours=5, minutes=30))
CHECKING = "Checking…"


def _call(token, method, payload):
    """curl uses Windows TLS. Python's own SSL handshake is slow on this PC."""
    body = json.dumps(payload).encode("utf-8")
    curl = shutil.which("curl.exe") or shutil.which("curl")
    url = f"https://api.telegram.org/bot{token}/{method}"
    limit = 35 if method == "getUpdates" else 12
    if not curl:
        request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=limit) as response:
            return json.loads(response.read().decode("utf-8"))
    proc = subprocess.run(
        [curl, "-sS", "-m", str(limit), "-H", "Content-Type: application/json", "--data-binary", "@-", url],
        input=body,
        capture_output=True,
        timeout=limit + 5,
    )
    if proc.returncode != 0 or not proc.stdout:
        detail = proc.stderr.decode("utf-8", errors="replace")[:180]
        raise urllib.error.URLError(detail or "telegram call failed")
    data = json.loads(proc.stdout.decode("utf-8"))
    if not data.get("ok"):
        raise urllib.error.URLError(str(data.get("description") or "telegram rejected the call")[:180])
    return data


REACTIONS = {
    "true": "👍",
    "false": "👎",
    "misleading": "🤔",
    "unverified": "👀",
    "chat": "👋",
}


def _react(token, chat_id, message_id, emoji):
    if chat_id is None or message_id is None:
        return
    try:
        _call(token, "setMessageReaction", {
            "chat_id": chat_id,
            "message_id": message_id,
            "reaction": [{"type": "emoji", "emoji": emoji}],
        })
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        print(f"Reaction skipped: {error}")


def _answer(text, session=""):
    cleaned = (text or "").strip()
    lowered = cleaned.lower()
    if lowered in HELP_TRIGGERS:
        return START, "👋"
    if lowered == "/demo":
        return DEMO, "👋"
    if lowered.startswith("/check"):
        cleaned = cleaned[6:].strip() or cleaned
    result = check_claim(cleaned, session=session)
    return format_reply(result), REACTIONS.get(result.get("verdict"), "👀")


def _is_quick(text):
    lowered = (text or "").strip().lower()
    if lowered in HELP_TRIGGERS or lowered == "/demo":
        return True
    if lowered == "/check":
        return True
    return (
        is_small_talk(text)
        and not is_assistant_request(text)
        and not is_training_request(text)
    )


def run(token):
    print(
        "NermaiPar Telegram online at",
        datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
    )
    offset = None
    while True:
        try:
            payload = {"timeout": 20}
            if offset is not None:
                payload["offset"] = offset
            data = _call(token, "getUpdates", payload)
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message") or update.get("edited_message") or {}
                chat = message.get("chat") or {}
                chat_id = chat.get("id")
                text = message.get("text") or message.get("caption") or ""
                if chat_id is None or not text:
                    continue
                message_id = message.get("message_id")
                user = message.get("from") or {}
                session = f"{chat_id}:{user.get('id', '')}"
                if _is_quick(text):
                    reply, reaction = _answer(text, session=session)
                    _call(token, "sendMessage", {
                        "chat_id": chat_id,
                        "text": reply[:4000],
                        "reply_to_message_id": message_id,
                    })
                    if reaction:
                        _react(token, chat_id, message_id, reaction)
                    continue
                pending = _call(token, "sendMessage", {
                    "chat_id": chat_id,
                    "text": CHECKING,
                    "reply_to_message_id": message_id,
                })
                reply, reaction = _answer(text, session=session)
                sent_id = (pending.get("result") or {}).get("message_id")
                if sent_id is None:
                    continue
                _call(token, "editMessageText", {
                    "chat_id": chat_id,
                    "message_id": sent_id,
                    "text": reply[:4000],
                })
                if reaction:
                    _react(token, chat_id, message_id, reaction)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:180]
            print(f"Telegram call failed: {detail}")
            time.sleep(3)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, subprocess.TimeoutExpired) as error:
            print(f"Network hiccup: {error}")
            time.sleep(2)