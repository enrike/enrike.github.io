#!/usr/bin/env python3
"""One-off migration: TiddlyWiki (old index.html) -> content/*.md + media/.

Usage: python3 tools/migrate.py OLD_TIDDLYWIKI.html
Kept in the repo only as a record of how the content was converted.
"""
import base64, html, io, json, os, re, sys, unicodedata, urllib.request
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRIES = os.path.join(ROOT, "content", "entries")
MEDIA = os.path.join(ROOT, "media")
SECTIONS = ["music", "installations", "publications", "software"]
SKIP = {"Presentation", "Test", "All", "All by date descending", "DefaultTiddlers",
        "PageTemplate", "StyleSheet", "Installations", "Music", "Publications"}
DROP_TAGS = {"enrike", "general", "$:/tags/SideBar"}
MAXW = 1600


def load(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r'<script class="tiddlywiki-tiddler-store" type="application/json">(.*?)</script>', s, re.S)
    return json.loads(m.group(1))


def tags_of(s):
    return [a or b for a, b in re.findall(r"\[\[(.*?)\]\]|(\S+)", s or "")]


def slugify(s, n=60):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s or "entry"


def pick_date(t):
    """Return (YYYY-MM-DD, guessed?)."""
    d = t.get("date", "")
    if re.match(r"\d{8}", d):
        return f"{d[:4]}-{d[4:6]}-{d[6:8]}", False
    text = t.get("text", "")
    m = re.search(r"\b((?:19|20)\d\d)[/.-](\d\d)[/.-](\d\d)\b", text)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}", False
    m = re.search(r"\b(\d\d)[/.-](\d\d)[/.-]((?:19|20)\d\d)\b", text)
    if m and int(m[2]) <= 12:
        return f"{m[3]}-{m[2]}-{m[1]}", False
    c = t.get("created", "")
    # 2011-12-03 is when the old site was bulk-imported: the date is meaningless.
    if c.startswith("20111203"):
        m = re.search(r"\b(199\d|200\d|201[01])\b", text + " " + t["title"])
        if m:
            return f"{m[1]}-01-01", True
    return f"{c[:4]}-{c[4:6]}-{c[6:8]}", c.startswith("20111203")


def save_image(data_or_url, name):
    """Write a web-sized copy into media/, return its site path (or None)."""
    try:
        if isinstance(data_or_url, bytes):
            raw = data_or_url
        elif data_or_url.startswith("http"):
            req = urllib.request.Request(data_or_url, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=20).read()
        else:
            raw = open(os.path.join(ROOT, data_or_url), "rb").read()
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as e:  # dead link etc.
        print("  ! image failed:", str(data_or_url)[:80], e)
        return None
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "transparency" in im.info or im.mode in ("LA", "P") else "RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
    base = slugify(os.path.splitext(os.path.basename(name))[0], 50)
    out = f"{base}.webp"
    i = 2
    while os.path.exists(os.path.join(MEDIA, out)):
        out = f"{base}-{i}.webp"; i += 1
    im.save(os.path.join(MEDIA, out), "WEBP", quality=82, method=6)
    return f"/media/{out}"


def convert(text, links, images):
    """TiddlyWiki wikitext -> the small Markdown dialect build.py understands."""
    text = text.replace("\r\n", "\n").strip("\n")
    # """ hard-linebreak blocks -> preformatted
    text = re.sub(r'(?ms)^"""\n(.*?)\n"""$', lambda m: "```\n" + m[1] + "\n```", text)
    out, quote = [], False
    for line in text.split("\n"):
        if line.startswith("<<<"):
            quote = not quote
            rest = line[3:].strip()
            if not quote and rest:
                out.append("> — " + rest)
            continue
        m = re.match(r"^\s*(!{1,5})\s*(.*)$", line)
        if m:
            line = "#" * min(len(m[1]) + 1, 6) + " " + m[2].strip()
        line = re.sub(r"^\*\* ", "  - ", line)
        line = re.sub(r"^\* ", "- ", line)
        out.append(("> " + line) if quote and line else (">" if quote else line))
    text = "\n".join(out)

    def img(m):
        src = m[1].split("|")[-1].strip()
        if src not in images:
            images[src] = save_image(src, src) or src
        return f"![]({images[src]})"
    text = re.sub(r"\[img[^\[\]]*\[([^\]]+)\]\]", img, text)

    def link(m):
        inner = m[1]
        if "|" in inner:
            label, target = inner.split("|", 1)
        else:
            label = target = inner
        if re.match(r"(https?:|mailto:)", target):
            return f"[{label}]({target})"
        target = html.unescape(target.replace("%2C", ","))
        if target in links:
            return f"[{label.replace('%2C', ',')}]({links[target]})"
        return label
    text = re.sub(r"\[\[([^\]]+)\]\]", link, text)
    text = re.sub(r"''(.+?)''", lambda m: f"**{m[1].strip()}**", text)
    text = re.sub(r"(?<![:/\w])//([^/\n]+?)//", r"*\1*", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def main():
    tw = load(sys.argv[1])
    os.makedirs(ENTRIES, exist_ok=True)
    os.makedirs(MEDIA, exist_ok=True)
    by_title = {t["title"]: t for t in tw}
    images = {}
    # binary image tiddlers
    for t in tw:
        if t.get("type", "").startswith("image/"):
            images[t["title"]] = save_image(base64.b64decode(t["text"]), t["title"])

    items = [t for t in tw if not t["title"].startswith("$:/") and t["title"] not in SKIP
             and not t.get("type", "").startswith("image/")]
    links, meta, used = {}, {}, set()
    for t in items:
        date, guess = pick_date(t)
        slug = slugify(t["title"])
        while (date[:4], slug) in used:
            slug += "-2"
        used.add((date[:4], slug))
        meta[t["title"]] = (date, guess, slug)
        links[t["title"]] = f"/{date[:4]}/{slug}/"

    guesses = []
    for t in items:
        date, guess, slug = meta[t["title"]]
        tags = [x for x in tags_of(t.get("tags")) if x not in DROP_TAGS]
        secs = [s for s in SECTIONS if s in tags]
        kinds = [x for x in tags if x not in SECTIONS]
        body = convert(t.get("text", ""), links, images)
        head = [f"title: {t['title']}", f"date: {date}"]
        if secs:
            head.append("sections: " + " ".join(secs))
        if kinds:
            head.append("tags: " + " ".join(kinds))
        if guess:
            head.append("date-approx: yes")
            guesses.append(f"{date}  {t['title']}")
        fn = os.path.join(ENTRIES, f"{date}-{slug}.md")
        with open(fn, "w", encoding="utf-8") as f:
            f.write("---\n" + "\n".join(head) + "\n---\n\n" + body)

    # Home page = the old "Presentation" tiddler.
    home = convert(by_title["Presentation"]["text"], links, images)
    home = home.replace("## About", "{{latest}}\n\n## About", 1)
    with open(os.path.join(ROOT, "content", "home.md"), "w", encoding="utf-8") as f:
        f.write(home)
    print(len(items), "entries;", len([v for v in images.values() if v]), "images")
    print("Approximate dates (check):\n  " + "\n  ".join(sorted(guesses)))


if __name__ == "__main__":
    main()
