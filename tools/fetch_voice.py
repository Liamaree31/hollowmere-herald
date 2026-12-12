#!/usr/bin/env python3
"""Fetch an edition's voice-note segments from ElevenLabs and join them.

Run on the home PC (the cloud session can't reach ElevenLabs' file host).

No API key needed when tools/voice/<date>.urls.json exists (signed links
Claude commits; they expire after a few hours):

    python tools/fetch_voice.py 2026-12-13
    python tools/build.py
    git add -A && git commit -m "Voice note for 2026-12-13" && git push

Without a urls file it falls back to the ElevenLabs API with ELEVENLABS_API_KEY set.

The API key is read from the environment only. Never commit it.
Segments are listed in tools/voice/<date>.json (ElevenLabs history item ids).
Output: content/<date>/voice.mp3, and "voice_note": "voice.mp3" in edition.json.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.elevenlabs.io/v1/history/{}/audio"


def fetch(item_id: str, key: str) -> bytes:
    req = urllib.request.Request(API.format(item_id), headers={"xi-api-key": key})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch_url(url: str) -> bytes:
    if not url.startswith("https://elevenlabsusercontent.com/"):
        raise SystemExit(f"Refusing unexpected host: {url[:60]}")
    req = urllib.request.Request(url, headers={"User-Agent": "hollowmere-herald"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python tools/fetch_voice.py YYYY-MM-DD")
        return 2
    date = sys.argv[1]
    urls_file = ROOT / "tools" / "voice" / f"{date}.urls.json"
    spec = json.loads((ROOT / "tools" / "voice" / f"{date}.json").read_text(encoding="utf-8"))
    urls = json.loads(urls_file.read_text(encoding="utf-8"))["urls"] if urls_file.exists() else None
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if urls is None and not key:
        print(f"No {urls_file.name} and no ELEVENLABS_API_KEY. Ask Claude for fresh download links.")
        return 2
    edir = ROOT / "content" / date
    out = edir / "voice.mp3"

    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, seg in enumerate(spec["segments"], 1):
            p = Path(tmp) / f"{i:02d}.mp3"
            try:
                data = fetch_url(urls[i - 1]) if urls else fetch(seg["history_item_id"], key)
            except urllib.error.HTTPError as e:
                print(f"Segment {i} failed (HTTP {e.code}). The links have probably expired; ask Claude for fresh ones.")
                return 1
            p.write_bytes(data)
            print(f"  got segment {i} ({seg['speaker']}, {p.stat().st_size // 1024} KB)")
            parts.append(p)

        if shutil.which("ffmpeg"):
            lst = Path(tmp) / "list.txt"
            lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                 "-i", str(lst), "-ar", "44100", "-ac", "1", "-b:a", "128k", str(out)],
                check=True,
            )
        else:
            # Plain MP3 frames join fine for playback in browsers.
            with out.open("wb") as f:
                for p in parts:
                    f.write(p.read_bytes())

    ed_path = edir / "edition.json"
    ed = json.loads(ed_path.read_text(encoding="utf-8"))
    ed["voice_note"] = "voice.mp3"
    ed_path.write_text(json.dumps(ed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB) and set voice_note.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
