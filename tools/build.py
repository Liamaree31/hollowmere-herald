#!/usr/bin/env python3
"""Build the Hollowmere Herald static site.

Reads every content/YYYY-MM-DD/edition.json and writes plain HTML pages:

  index.html                      latest edition (front page)
  e/YYYY-MM-DD/index.html         that day's front page
  e/YYYY-MM-DD/<slug>/index.html  one page per article (share these on Discord)
  archive/index.html              every edition by date
  tags/index.html                 every section and tag
  tags/<tag>/index.html           every article with that section or tag
  data/archive.json               flat list of every article (for checking past coverage)
  feed.xml                        RSS feed of the latest articles

Usage:  python3 tools/build.py          (needs Jinja2: pip install jinja2)
        python3 tools/build.py --check  (validate content only, write nothing)
        python3 tools/build.py --check --pending  (same, but pictures listed in
            tools/assets/<date>.json may still be missing; Actions fetches them)
See EDITIONS.md for the edition format.
"""
import datetime as dt, html, json, re, shutil, sys
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse

try:
    import jinja2
except ImportError:
    sys.exit("Jinja2 is missing. Run: python3 -m pip install jinja2")

ROOT = Path(__file__).resolve().parent.parent
CONTENT, TEMPLATES = ROOT / "content", ROOT / "templates"
GENERATED = ["index.html", "e", "archive", "tags", "data", "feed.xml"]
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
WRITERS = SITE["writers"]
SECTIONS = SITE["sections"]
BLOCK_KINDS = {"p", "h", "list", "note", "quote", "image"}


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def md(text):
    """Escape, then allow **bold**, *italic*, [text](https://url) and line breaks."""
    t = html.escape(text or "", quote=True)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               lambda m: f'<a href="{m.group(2)}" rel="noopener" target="_blank">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return jinja2.utils.markupsafe.Markup(t.replace("\n", "<br>"))


def plain(text):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text or "")
    return re.sub(r"\*+", "", t)


def nice_date(d, fmt="long"):
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    if fmt == "long":
        return f"{d:%A} {d.day} {d:%B %Y}"
    if fmt == "short":
        return f"{d.day} {d:%b %Y}"
    if fmt == "dow":
        return f"{d:%a}"
    if fmt == "day":
        return str(d.day)
    if fmt == "month":
        return f"{d:%B %Y}"
    return d.isoformat()


class Problem(Exception):
    pass


def load_editions():
    editions, problems = [], []
    for folder in sorted(CONTENT.iterdir()):
        f = folder / "edition.json"
        if not (folder.is_dir() and f.exists()):
            continue
        try:
            ed = json.loads(f.read_text(encoding="utf-8"))
            check_edition(ed, folder)
            editions.append(ed)
        except (Problem, ValueError, KeyError) as e:
            problems.append(f"{folder.name}: {e}")
    if problems:
        sys.exit("Content problems:\n  " + "\n  ".join(problems))
    editions.sort(key=lambda e: e["date"], reverse=True)
    return editions


def pending_files():
    """With --pending, files listed in tools/assets/<date>.json (fetched later by
    GitHub Actions) count as present, so a fresh edition can be checked before
    its pictures are downloaded."""
    out = {}
    if "--pending" not in sys.argv:
        return out
    for f in (ROOT / "tools" / "assets").glob("*.json"):
        spec = json.loads(f.read_text(encoding="utf-8"))
        out[f.stem] = {x["path"] for x in spec.get("files", [])}
    return out


PENDING = pending_files()


def present(folder, rel):
    return (folder / rel).exists() or rel in PENDING.get(folder.name, set())


def need(cond, msg):
    if not cond:
        raise Problem(msg)


def check_edition(ed, folder):
    need(ed.get("date") == folder.name, f"date must match folder name ({folder.name})")
    dt.date.fromisoformat(ed["date"])
    need(ed.get("articles"), "needs at least one article")
    for s in ed.get("summary", []):
        need(s.get("by") in WRITERS, f"summary 'by' must be one of {list(WRITERS)}")
    seen = set()
    for a in ed["articles"]:
        where = f"article '{a.get('slug')}'"
        for k in ("slug", "title", "hype", "section", "lead", "body"):
            need(a.get(k), f"{where} is missing '{k}'")
        need(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a["slug"]), f"{where}: slug must be lowercase-with-dashes")
        need(a["slug"] not in seen, f"{where}: slug used twice")
        seen.add(a["slug"])
        need(a["section"] in SECTIONS, f"{where}: section must be one of {SECTIONS}")
        need(a["lead"] in WRITERS, f"{where}: lead must be one of {list(WRITERS)}")
        need(a.get("with", a["lead"]) in WRITERS, f"{where}: with must be one of {list(WRITERS)}")
        for b in a["body"]:
            kinds = BLOCK_KINDS & set(b)
            need(len(kinds) == 1, f"{where}: each body block needs exactly one of {sorted(BLOCK_KINDS)}")
            if "note" in b:
                need(b["note"] in WRITERS and b.get("text"), f"{where}: note blocks need a writer and text")
            if "image" in b:
                need(present(folder, b["image"]), f"{where}: missing image {b['image']}")
        if a.get("image") and not a["image"].startswith("http"):
            need(present(folder, a["image"]), f"{where}: missing image {a['image']}")
        for s in a.get("sources", []):
            need(urlparse(s.get("url", "")).scheme == "https", f"{where}: source urls must be https")
    m = ed.get("masthead") or {}
    if m.get("image"):
        need(present(folder, m["image"]), f"missing masthead image {m['image']}")
    if ed.get("voice_note"):
        need((folder / ed["voice_note"]).exists(), f"missing voice note {ed['voice_note']}")
    if ed.get("weather"):
        check_weather(ed["weather"])


def check_weather(w):
    """Light check of the optional weather box: text is text, temperatures are numbers."""
    def day(d, where, texts):
        need(isinstance(d, dict) and d.get("label"), f"{where} needs a 'label'")
        for k in texts:
            need(isinstance(d.get(k, ""), str), f"{where}: '{k}' must be text")
        for k in ("min", "max"):
            need(k not in d or (isinstance(d[k], (int, float)) and not isinstance(d[k], bool)), f"{where}: '{k}' must be a number")
    need(isinstance(w, dict) and w.get("place") and w.get("today"), "weather needs 'place' and 'today'")
    for k in ("place", "source", "flag"):
        need(isinstance(w.get(k, ""), str), f"weather: '{k}' must be text")
    day(w["today"], "weather today", ("label", "summary", "rain", "wind", "uv", "sun", "note"))
    need(w["today"].get("by", "vex") in WRITERS, f"weather today: 'by' must be one of {list(WRITERS)}")
    need(isinstance(w.get("next", []), list), "weather: 'next' must be a list")
    for d in w.get("next", []):
        day(d, "weather next", ("label", "summary"))


def enrich(editions):
    """Add urls and derived fields every template can use. Urls are relative to the site root."""
    all_articles = []
    for i, ed in enumerate(editions):
        d = ed["date"]
        ed["url"] = f"e/{d}/"
        ed["title_date"] = nice_date(d)
        ed["newer"] = editions[i - 1] if i > 0 else None
        ed["older"] = editions[i + 1] if i + 1 < len(editions) else None
        asset = lambda p: p if p.startswith("http") else f"content/{d}/{p}"
        if (ed.get("masthead") or {}).get("image"):
            ed["masthead"]["url"] = asset(ed["masthead"]["image"])
        ed["voice_url"] = asset(ed["voice_note"]) if ed.get("voice_note") else None
        for c in ed.get("calendar", []):
            c["dow"], c["day"] = nice_date(c["date"], "dow"), nice_date(c["date"], "day")
        arts = ed["articles"]
        for j, a in enumerate(arts):
            a["date"] = d
            a["edition"] = ed
            a["url"] = f"e/{d}/{a['slug']}/"
            a["image_url"] = asset(a["image"]) if a.get("image") else None
            a["with"] = a.get("with", a["lead"])
            a["lead_writer"], a["with_writer"] = WRITERS[a["lead"]], WRITERS[a["with"]]
            a["all_tags"] = [a["section"]] + [t for t in a.get("tags", []) if t != a["section"]]
            a["tag_links"] = [{"name": t, "url": f"tags/{slugify(t)}/"} for t in a["all_tags"]]
            a["prev"] = arts[j - 1] if j > 0 else None
            a["next"] = arts[j + 1] if j + 1 < len(arts) else None
            a["read_minutes"] = a.get("read_minutes") or max(1, round(sum(
                len(plain(b.get("p") or b.get("text") or " ".join(b.get("list", []))).split())
                for b in a["body"]) / 220))
            for b in a["body"]:
                if "image" in b:
                    b["url"] = asset(b["image"])
            all_articles.append(a)
    return all_articles


def tag_index(articles):
    tags = {}
    for name in SECTIONS:
        tags[name] = {"name": name, "slug": slugify(name), "url": f"tags/{slugify(name)}/", "section": True, "articles": []}
    for a in articles:
        for t in a["all_tags"]:
            entry = tags.setdefault(t, {"name": t, "slug": slugify(t), "url": f"tags/{slugify(t)}/", "section": False, "articles": []})
            entry["articles"].append(a)
    for t in tags.values():
        t["count"] = len(t["articles"])
    return tags


def main():
    editions = load_editions()
    if "--check" in sys.argv:
        print(f"OK: {len(editions)} editions, {sum(len(e['articles']) for e in editions)} articles")
        return
    articles = enrich(editions)
    tags = tag_index(articles)
    sections = [tags[s] for s in SECTIONS]
    other_tags = sorted((t for t in tags.values() if not t["section"]), key=lambda t: (-t["count"], t["name"].lower()))
    months = {}
    for ed in editions:
        months.setdefault(nice_date(ed["date"], "month"), []).append(ed)

    env = jinja2.Environment(loader=jinja2.FileSystemLoader(TEMPLATES), autoescape=True,
                             trim_blocks=True, lstrip_blocks=True, undefined=jinja2.StrictUndefined)
    env.filters.update(md=md, plain=plain, date=nice_date, slugify=slugify,
                       domain=lambda u: urlparse(u).hostname.removeprefix("www."))
    common = dict(site=SITE, writers=WRITERS, sections=sections, other_tags=other_tags,
                  latest=editions[0], built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))

    for name in GENERATED:
        p = ROOT / name
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()

    def write(rel, template, **ctx):
        depth = rel.count("/")
        root = "../" * depth
        page_url = SITE["base_url"] + rel.removesuffix("index.html")
        out = ROOT / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(env.get_template(template).render(root=root, page_url=page_url, **common, **ctx), encoding="utf-8")

    for i, ed in enumerate(editions):
        write(f"e/{ed['date']}/index.html", "edition.html", edition=ed, is_latest=i == 0, page="edition")
        for a in ed["articles"]:
            write(f"e/{ed['date']}/{a['slug']}/index.html", "article.html", edition=ed, article=a, page="article")
    write("index.html", "edition.html", edition=editions[0], is_latest=True, page="home")
    write("archive/index.html", "archive.html", editions=editions, months=months, page="archive")
    write("tags/index.html", "tags.html", page="tags")
    for t in tags.values():
        write(f"tags/{t['slug']}/index.html", "tag.html", tag=t, page="tag")

    data = [{"date": a["date"], "slug": a["slug"], "title": a["title"], "hype": a["hype"],
             "section": a["section"], "tags": a.get("tags", []), "lead": a["lead"],
             "url": SITE["base_url"] + a["url"], "sources": a.get("sources", [])} for a in articles]
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/archive.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    items = []
    for a in articles[:40]:
        when = dt.datetime.fromisoformat(a["date"] + "T06:00:00+10:00")
        link = SITE["base_url"] + a["url"]
        items.append(f"<item><title>{html.escape(a['title'])}</title><link>{link}</link><guid>{link}</guid>"
                     f"<pubDate>{format_datetime(when)}</pubDate><category>{html.escape(a['section'])}</category>"
                     f"<description>{html.escape(plain(a['hype']))}</description></item>")
    (ROOT / "feed.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        f"<title>{html.escape(SITE['title'])}</title><link>{SITE['base_url']}</link>"
        f"<description>{html.escape(SITE['motto'])}</description>{''.join(items)}</channel></rss>", encoding="utf-8")
    print(f"Built {len(editions)} editions, {len(articles)} articles, {len(tags)} tag pages.")


if __name__ == "__main__":
    main()
