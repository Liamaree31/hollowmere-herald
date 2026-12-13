#!/usr/bin/env python3
"""Download an edition's pictures from ElevenLabs into content/<date>/.

Runs in GitHub Actions (the cloud session that writes the paper can't reach
ElevenLabs' file host). The list lives in tools/assets/<date>.json:

    {
      "edition": "2026-12-14",
      "expires_utc": "2026-12-14T14:00Z",
      "files": [
        {"path": "img/masthead.jpg", "url": "https://elevenlabsusercontent.com/...signed..."}
      ]
    }

Pictures saved as .jpg are converted to JPEG, at most 1600 px wide (needs Pillow).
Files that already exist are left alone. Exits 1 if any file couldn't be fetched.

Usage: python tools/fetch_assets.py 2026-12-14
"""
import io
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "https://elevenlabsusercontent.com/"
MAX_W = 1600


def get(url: str) -> bytes:
    if not url.startswith(HOST):
        raise ValueError(f"unexpected host: {url[:60]}")
    req = urllib.request.Request(url, headers={"User-Agent": "hollowmere-herald"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def save(data: bytes, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() in (".jpg", ".jpeg"):
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im = im.convert("RGB")
        if im.width > MAX_W:
            im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
        im.save(out, "JPEG", quality=85, optimize=True, progressive=True)
    else:
        out.write_bytes(data)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python tools/fetch_assets.py YYYY-MM-DD")
        return 2
    date = sys.argv[1]
    spec_file = ROOT / "tools" / "assets" / f"{date}.json"
    if not spec_file.exists():
        print(f"No {spec_file.relative_to(ROOT)}; nothing to fetch.")
        return 0
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    folder = (ROOT / "content" / date).resolve()
    failed = []
    for item in spec.get("files", []):
        out = (folder / item["path"]).resolve()
        if folder not in out.parents:
            failed.append(f"{item['path']} (path leaves the edition folder)")
            continue
        if out.exists():
            print(f"  have {item['path']}")
            continue
        try:
            save(get(item["url"]), out)
            print(f"  got {item['path']} ({out.stat().st_size // 1024} KB)")
        except (urllib.error.URLError, ValueError, OSError) as e:
            failed.append(f"{item['path']} ({e})")
    if failed:
        print("Couldn't fetch:\n  " + "\n  ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
