# Discord

Posts each edition as a new thread in the Herald's forum channel.

- `editions/<date>.json`: the post for that day (thread name, message lines, up to 5 forum tags by name).
- `post_edition.py`: sends it. Reads the webhook URL from the `HERALD_DISCORD_WEBHOOK` environment variable, so the URL never touches this repo. Attaches `content/<date>/voice.mp3` when it exists.
- `tags.json` (optional, not secret): forum tag names to tag IDs. Copy `tags.example.json` and fill in the IDs. Without it the post goes up with no tags. A webhook can't look tag IDs up by itself.

Try it first with `--dry-run`, which prints the post and sends nothing:

    python3 discord/post_edition.py 2026-12-13 --dry-run

## Automatic posting

`.github/workflows/post-edition.yml` ("Publish edition and post to Discord")
runs by itself when a new `editions/<date>.json` is pushed to `main`, so the
daily run pushes that file in its last commit, once everything else is in. Then:

1. downloads the pictures in `tools/assets/<date>.json` and the voice note in
   `tools/voice/<date>.urls.json` (signed ElevenLabs links, good until 14:00 UTC);
   the cloud session that writes the paper can't reach that host, GitHub can,
2. builds the site, commits and pushes it, and waits until the page is live,
3. posts to Discord with the webhook from the repo secret `HERALD_DISCORD_WEBHOOK`,
4. writes `posted/<date>`. A date with that file is never posted again.

If a picture or the build fails, nothing is published or posted. A failed
voice note only means the post goes out without it.

Dry run (posts nothing, publishes nothing): push `discord/dry-run-request`
with a date or `latest` on its first line, or use Run workflow in the Actions
tab. The findings land in `discord/last-dry-run.md`.

## Voice note first (by hand)

If an edition has a voice note, fetch it before posting so the post can attach it:

    git pull
    python tools/fetch_voice.py 2026-12-13
    python tools/build.py
    git add -A && git commit -m "Voice note for 2026-12-13" && git push

No API key needed. The download links live in `tools/voice/<date>.urls.json`;
they're signed and expire a few hours after Claude makes them (time in the file).
If the script says a segment failed with HTTP 403, ask Claude for fresh links.
The segment list lives in `tools/voice/<date>.json`.
