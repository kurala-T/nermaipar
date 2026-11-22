"""One OpenRouter test call. Gemini is still first in the live bots.

Run from the project root:

  D:\\NermaiPar\\venv\\Scripts\\python.exe bot/openrouter_test.py

Put OPENROUTER_API_KEY in .env (see .env.example). Create a key at https://openrouter.ai/keys
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "bot") not in sys.path:
    sys.path.insert(0, str(ROOT / "bot"))

from check import DEFAULT_OPENROUTER_MODEL, OPENROUTER_URL, openrouter_check  # noqa: E402


def load_env():
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def ping():
    """Raw chat completion. Prints status only, never the API key."""
    key = os.environ.get("OPENROUTER_API_KEY") or ""
    if not key:
        print("OPENROUTER_API_KEY is missing.")
        print("Create a key at https://openrouter.ai/keys")
        print("Then add it to .env (do not commit .env).")
        return 2

    model = os.environ.get("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": 40,
        "messages": [{"role": "user", "content": "Reply with the single word pong."}],
    }).encode("utf-8")

    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        print("curl is required on this PC for OpenRouter TLS.")
        return 1

    header_path = None
    try:
        fd, header_path = tempfile.mkstemp(prefix="nermai-or-test-")
        os.close(fd)
        with open(header_path, "w", encoding="utf-8") as handle:
            handle.write("Content-Type: application/json\n")
            handle.write(f"Authorization: Bearer {key}\n")
            handle.write("HTTP-Referer: https://github.com/kurala-T/nermaipar\n")
            handle.write("X-OpenRouter-Title: NermaiPar\n")
        proc = subprocess.run(
            [
                curl, "-sS", "-m", "20", "-w", "\nHTTP_CODE:%{http_code}",
                "-H", f"@{header_path}",
                "--data-binary", "@-",
                OPENROUTER_URL,
            ],
            input=body,
            capture_output=True,
            timeout=25,
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        print("OpenRouter call failed:", error)
        return 1
    finally:
        if header_path:
            try:
                os.remove(header_path)
            except OSError:
                pass

    raw = proc.stdout.decode("utf-8", errors="replace")
    if "HTTP_CODE:" in raw:
        payload, _, code = raw.rpartition("HTTP_CODE:")
        http_code = code.strip()
    else:
        payload, http_code = raw, "?"

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")[:200]
        print("curl exit", proc.returncode, err or "(no stderr)")
        return 1

    print("model", model)
    print("http", http_code)

    try:
        data = json.loads(payload.strip())
    except json.JSONDecodeError:
        print("Response was not JSON:", payload[:300])
        return 1

    if data.get("error"):
        message = str((data.get("error") or {}).get("message") or data["error"])
        print("OpenRouter error:", message[:300])
        return 1

    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        print("Unexpected shape:", json.dumps(data)[:400])
        return 1

    print("reply:", str(text).strip())
    return 0


def smoke_check():
    """Same path the bots use when Gemini returns nothing."""
    sample = "ISRO launched a satellite this week."
    result = openrouter_check(sample, notes="", reading=sample)
    if not result:
        print("openrouter_check returned nothing (timeout, bad JSON, or no key).")
        return 1
    print("check_claim engine:", result.get("engine"))
    print("verdict:", result.get("verdict"))
    print("answer:", (result.get("answer") or "")[:200])
    return 0


def main():
    load_env()
    print("=== OpenRouter ping ===")
    code = ping()
    if code != 0:
        return code
    print()
    print("=== Bot fallback check ===")
    return smoke_check()


if __name__ == "__main__":
    raise SystemExit(main())