#!/usr/bin/env python3
"""Post one Herald edition to the Discord forum channel through a webhook.

The webhook URL is a secret. It is read from the HERALD_DISCORD_WEBHOOK
environment variable and never stored in this repo.

Usage (from the repo root):
  python3 discord/post_edition.py 2026-12-13 --dry-run   # show what would be sent
  python3 discord/post_edition.py 2026-12-13             # post it

What it sends: a new forum thread named after the edition, the intro and links
from discord/editions/<date>.json, the voice note (content/<date>/voice.mp3)
when it exists, and forum tags when discord/tags.json maps their names to IDs.
Standard library only.
"""
import argparse, json, mimetypes, os, sys, urllib.error, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_FILE = 10 * 1024 * 1024  # Discord's upload cap without a server boost


def load_tags():
    f = ROOT / "discord" / "tags.json"
    if not f.exists():
        return {}
    return {k: str(v) for k, v in json.loads(f.read_text(encoding="utf-8")).items() if v}


def build(date):
    spec = json.loads((ROOT / "discord" / "editions" / f"{date}.json").read_text(encoding="utf-8"))
    voice = ROOT / "content" / date / "voice.mp3"
    lines = list(spec["lines"])
    if voice.exists() and spec.get("voice_line"):
        lines += ["", spec["voice_line"]]
    content = "\n".join(lines)
    if len(content) > 2000:
        sys.exit(f"Message is {len(content)} characters; Discord allows 2000. Trim discord/editions/{date}.json.")
    payload = {"thread_name": spec["thread_name"][:100], "content": content,
               "allowed_mentions": {"parse": []}}
    tags, wanted = load_tags(), spec.get("tags", [])[:5]
    ids = [tags[t] for t in wanted if t in tags]
    missing = [t for t in wanted if t not in tags]
    if ids:
        payload["applied_tags"] = ids
    if voice.exists() and voice.stat().st_size > MAX_FILE:
        print(f"voice.mp3 is over 10 MB, so it is left off; the edition page still plays it.")
        voice = None
    elif not voice.exists():
        voice = None
    return payload, voice, missing


def multipart(payload, voice):
    boundary = uuid.uuid4().hex
    parts = [(f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
              'Content-Type: application/json\r\n\r\n').encode() + json.dumps(payload).encode() + b"\r\n"]
    if voice:
        ctype = mimetypes.guess_type(voice.name)[0] or "audio/mpeg"
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="files[0]"; '
                      f'filename="hollowmere-herald-{voice.parent.name}.mp3"\r\n'
                      f"Content-Type: {ctype}\r\n\r\n").encode() + voice.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", help="edition date, YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true", help="print the post, send nothing")
    a = ap.parse_args()
    payload, voice, missing = build(a.date)
    if missing:
        print("No tag IDs for: " + ", ".join(missing) + " (add them to discord/tags.json). Posting without those.")
    if a.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        print("voice note:", voice.relative_to(ROOT) if voice else "none")
        return
    url = os.environ.get("HERALD_DISCORD_WEBHOOK", "").strip()
    if not url.startswith("https://discord.com/api/webhooks/"):
        sys.exit("Set HERALD_DISCORD_WEBHOOK to the forum channel's webhook URL first.")
    body, ctype = multipart(payload, voice)
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + "wait=true", data=body,
                                 headers={"Content-Type": ctype, "User-Agent": "HollowmereHerald (static site, 1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            msg = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"Discord said {e.code}: {e.read().decode(errors='replace')[:500]}")
    print("Posted. Thread id:", msg.get("channel_id"), "message id:", msg.get("id"))


if __name__ == "__main__":
    main()
