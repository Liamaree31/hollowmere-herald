# Discord

Posts each edition as a new thread in the Herald's forum channel.

- `editions/<date>.json`: the post for that day (thread name, message lines, up to 5 forum tags by name).
- `post_edition.py`: sends it. Reads the webhook URL from the `HERALD_DISCORD_WEBHOOK` environment variable, so the URL never touches this repo. Attaches `content/<date>/voice.mp3` when it exists.
- `tags.json` (optional, not secret): forum tag names to tag IDs. Copy `tags.example.json` and fill in the IDs. Without it the post goes up with no tags. A webhook can't look tag IDs up by itself.

Try it first with `--dry-run`, which prints the post and sends nothing:

    python3 discord/post_edition.py 2026-12-13 --dry-run

## Voice note first

If an edition has a voice note, fetch it before posting so the post can attach it:

    git pull
    python tools/fetch_voice.py 2026-12-13
    python tools/build.py
    git add -A && git commit -m "Voice note for 2026-12-13" && git push

No API key needed. The download links live in `tools/voice/<date>.urls.json`;
they're signed and expire a few hours after Claude makes them (time in the file).
If the script says a segment failed with HTTP 403, ask Claude for fresh links.
The segment list lives in `tools/voice/<date>.json`.
