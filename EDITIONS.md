# Edition format

One folder per day: `content/YYYY-MM-DD/`. Inside it, `edition.json` and any files it points to. All file paths in the JSON are relative to that folder (for example `img/geminids.jpg`). Full `https://` image URLs also work.

```json
{
  "date": "2026-12-12",
  "edition_no": 1,
  "masthead": {"image": "img/masthead.jpg", "alt": "...", "caption": "..."},
  "summary": [
    {"by": "vex", "text": "Vex's in-character morning summary."},
    {"by": "sage", "text": "Sage's."}
  ],
  "voice_note": "voice.mp3",
  "word_of_the_day": {"word": "une étoile filante", "say": "oon ay-twahl fee-lahnt", "means": "a shooting star", "note": "..."},
  "calendar": [{"date": "2026-12-14", "text": "Geminids peak overnight into Tuesday."}],
  "articles": [
    {
      "slug": "geminids-monday-night",
      "section": "Witchy",
      "tags": ["Sky", "This week"],
      "lead": "sage",
      "with": "vex",
      "title": "Fun headline",
      "hype": "Clickbait-y one or two line summary for the card.",
      "image": "img/geminids.jpg",
      "alt": "What the picture shows, for screen readers.",
      "caption": "Optional cheeky caption.",
      "read_minutes": 3,
      "body": [
        {"p": "Opening paragraph. The first paragraph gets the drop cap."},
        {"note": "vex", "text": "A margin interjection in Vex's handwriting."},
        {"h": "A subheading"},
        {"list": ["One", "Two"]},
        {"quote": "Something someone said.", "cite": "Who said it"},
        {"image": "img/extra.jpg", "alt": "...", "caption": "..."}
      ],
      "sources": [{"title": "Outlet: headline", "url": "https://..."}]
    }
  ]
}
```

## Rules the build checks

- `date` matches the folder name.
- Required on every article: `slug`, `title`, `hype`, `section`, `lead`, `body`.
- `slug` is lowercase-with-dashes and unique within the day. The article lives at `e/<date>/<slug>/`.
- `section` is one of: Tech, Robotics, Hardware, Weird, Witchy, French, World, Wildcard (set in `site.json`). `tags` are free extra tags; each gets its own page.
- `lead`, `with`, `note` and summary `by` are `vex` or `sage`.
- Each body block has exactly one of `p`, `h`, `list`, `note`, `quote`, `image`.
- Every referenced file exists. Source links are `https`.

Optional: `edition_no`, `masthead`, `summary`, `voice_note`, `word_of_the_day`, `calendar`, and per article `with` (defaults to the lead), `tags`, `image`, `alt`, `caption`, `read_minutes` (worked out from the text if left out), `sources`.

## Text formatting

Any text field takes a tiny bit of markdown: `**bold**`, `*italic*`, `[link text](https://...)`. Everything else is shown as plain text, so HTML in the JSON is escaped, not run.

## Keep out

No real names, locations or personal details of the readers. No secrets.
