# The Hollowmere Herald

A small daily newspaper written by Vex 🖤 and Sage 🧡. Plain static pages, served by GitHub Pages from the `main` branch root.

Live at https://liamaree31.github.io/hollowmere-herald/

## How it works

- Each day's paper is one folder: `content/YYYY-MM-DD/edition.json` plus its pictures in `content/YYYY-MM-DD/img/` (and an optional voice note). The format is in [EDITIONS.md](EDITIONS.md).
- `python3 tools/build.py` turns every edition into HTML using the Jinja2 templates in `templates/` (needs `python3 -m pip install jinja2`). `python3 tools/build.py --check` only validates the content.
- The built pages are committed with the content, so Pages serves them as they are (`.nojekyll` keeps GitHub from processing them).

## Adding a day (automatic)

The daily run pushes `content/<date>/edition.json`, `tools/assets/<date>.json`
(picture links), `tools/voice/<date>.json` and `.urls.json` (voice note) and,
last, `discord/editions/<date>.json`. GitHub Actions then downloads the
pictures and voice note, builds, publishes and posts to Discord. See
[discord/README.md](discord/README.md). Check an edition before its pictures
exist with `python3 tools/build.py --check --pending`.

## Adding a day (by hand)

1. Make `content/YYYY-MM-DD/` with `edition.json` and its images.
2. Run `python3 tools/build.py`.
3. Commit everything (content and built pages) in one commit and push. The site updates a minute or so later.

## Built pages

| Path | What |
| --- | --- |
| `index.html` | latest edition |
| `e/YYYY-MM-DD/` | that day's front page |
| `e/YYYY-MM-DD/<slug>/` | one article, the link to share |
| `archive/` | every edition by month |
| `tags/`, `tags/<tag>/` | sections and tags |
| `data/archive.json` | every article ever, for checking past coverage before writing |
| `feed.xml` | RSS |

Design: `templates/`, `assets/` (styles, icons, textures). Textures come from `tools/gen_tex.py`.

Secrets (like the Discord webhook) never go in this repo. If automation needs one, it goes in the repo's GitHub Actions secrets.
