#!/usr/bin/env python3
"""Build the static site from content/ into plain HTML files.

    python3 tools/build.py            # normal build (links like music/)
    python3 tools/build.py --local    # links point at .../index.html, so the
                                      # site can be browsed from disk

No dependencies. Generated: index.html, 404.html, redirects.json and the
folders events/ music/ installations/ publications/ software/ and archive/ (one page per entry, by year).
"""
import html, json, os, re, shutil, sys
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
LOCAL = "--local" in sys.argv

SITE = "enrike hurtado"
TAGLINE = "making rules to make music"
NAV = [("events", "Events"), ("music", "Music"), ("installations", "Installations"),
       ("publications", "Publications"), ("software", "Software")]
KIND = {"concert": "concert", "conference": "talk", "music": "music",
        "installations": "installation", "publications": "publication", "software": "software",
        "news": "news"}
# Events = uncategorised entries and entries explicitly assigned to Events.
FILTERS = ["concert", "talk", "news"]
# Old TiddlyWiki titles of entries that were merged into another one: old title -> current title.
OLD_TITLES = {
    "BIME hackday talk": "Conferencia BIME hackday",
    "concierto Astro Artian": "Bazterrak @ Arto Artian, Astra, Gernika, 14/06/2014",
    "Azunak + La Verbena Electrónica en el festi Explora el sábado 24 Septiembre en Bilbao": "Explora Festival, Bilbao",
    "concert @ Astro Artian. 14/07/2014": "Bazterrak @ Arto Artian, Astra, Gernika, 14/06/2014",
    "Fish Tank": "FishTank 2001-2026",
    "older music software": "ixi audio",
    "All": "Music selection (2005–2025)",
    "Arte y máquinas": "Arte y máquinas",
    "Artículo en revista Arte y políticas de identidad.": "Arte y máquinas",
    "Beca de creación CAF-Elhuyar 2016": "Beca creación artística CAF-Elhuyar 2016",
    "old interview at soundtoys": "Interview @ Soundtoys.net (2005/08/30)",
}
CSS_VERSION = __import__("hashlib").md5(open(os.path.join(ROOT, "style.css"), "rb").read()).hexdigest()[:8]
MONTHS = "January February March April May June July August September October November December".split()


# Open video, code and social destinations in a new tab; keep site navigation intact.
TAB_HOSTS = (
    "youtube.com", "youtu.be", "youtube-nocookie.com", "vimeo.com",
    "github.com", "githubusercontent.com", "instagram.com", "facebook.com",
    "fb.com", "twitter.com", "x.com", "linkedin.com", "myspace.com",
    "soundcloud.com", "bandcamp.com", "flickr.com", "dailymotion.com",
    "tiktok.com", "mastodon.social", "makusi.tabakalera.eus",
)


def external_tabs(document, own_hosts=()):
    """Update only matching anchor tags, preserving surrounding HTML verbatim."""
    offsets = [0]
    offsets.extend(m.end() for m in re.finditer(r"\n", document))
    edits = []

    class LinkParser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag != "a":
                return
            attrs = dict(attrs)
            href = attrs.get("href") or ""
            try:
                url = urlsplit(href)
                host = (url.hostname or "").lower()
            except ValueError:
                return
            if (not host or host in own_hosts or
                    (url.scheme and url.scheme not in ("http", "https"))):
                return
            platform = any(host == h or host.endswith("." + h) for h in TAB_HOSTS)
            download = ("download" in attrs or
                        re.search(r"\.(?:zip|tar\.gz|tgz|7z|rar|dmg|exe|msi|deb|rpm|sit)$",
                                  url.path, re.I))
            if not (platform or download):
                return
            original = self.get_starttag_text()
            updated = original
            if (attrs.get("target") or "").lower() != "_blank":
                updated = set_attribute(updated, "target", "_blank")
            rel = (attrs.get("rel") or "").split()
            # Preserve existing rel tokens and remove an explicit opener directive.
            new_rel = [token for token in rel if token.lower() != "opener"]
            for token in ("noopener", "noreferrer"):
                if token not in {value.lower() for value in new_rel}:
                    new_rel.append(token)
            if new_rel != rel:
                updated = set_attribute(updated, "rel", " ".join(new_rel))
            if updated != original:
                line, column = self.getpos()
                start = offsets[line - 1] + column
                edits.append((start, start + len(original), updated))

    parser = LinkParser(convert_charrefs=False)
    parser.feed(document)
    parser.close()
    for start, end, updated in reversed(edits):
        document = document[:start] + updated + document[end:]
    return document


def set_attribute(tag, name, value):
    # Tokenize attributes so a target= string inside another value cannot match.
    pattern = re.compile(r"""(\s+)([^\s=/>]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?""")
    for match in pattern.finditer(tag, 2):
        if match[2].lower() == name:
            return tag[:match.start()] + f'{match[1]}{name}="{value}"' + tag[match.end():]
    position = len(tag) - (2 if tag.endswith("/>") else 1)
    return tag[:position].rstrip() + f' {name}="{value}"' + tag[position:]


# ---------------------------------------------------------------- markdown
def esc(s):
    return html.escape(s, quote=True)


def inline(s):
    keep = []

    def hold(x):
        keep.append(x)
        return f"\x00{len(keep) - 1}\x00"

    s = re.sub(r"<[a-zA-Z/!][^>]*>", lambda m: hold(m[0]), s)          # raw html tags
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               lambda m: hold(f'<img src="{esc(m[2])}" alt="{esc(m[1])}" loading="lazy">'), s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: hold(f'<a href="{esc(m[2])}">') + m[1] + hold("</a>"), s)

    def auto(m):
        url, tail = m[1], ""
        while url and (url[-1] in ".,;:)!?»”\"'" or (url[-1] == "]" and url.count("]") > url.count("["))):
            tail = url[-1] + tail
            url = url[:-1]
        label = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
        return hold(f'<a href="{esc(url)}" class="url">{esc(label)}</a>') + tail
    s = re.sub(r"(https?://[^\s<>\x00]+)", auto, s)
    s = re.sub(r"&(?!#?\w+;)", "&amp;", s)
    s = re.sub(r"<(?![a-zA-Z/!])", "&lt;", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)
    return s


def markdown(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.split("\n")
    out, para, i = [], [], 0

    def flush():
        if not para:
            return
        block = "\n".join(para).strip()
        para.clear()
        if not block:
            return
        if re.match(r"<(iframe|div|figure|video|audio|table|p|ul|ol|blockquote|h\d)\b", block):
            out.append(block)
        elif all(re.match(r"\s*[-*] ", l) for l in block.split("\n")):
            items = "".join(f"<li>{inline(re.sub(r'^\s*[-*] ', '', l))}</li>" for l in block.split("\n"))
            out.append(f"<ul>{items}</ul>")
        else:
            out.append("<p>" + "<br>\n".join(inline(l.strip()) for l in block.split("\n")) + "</p>")

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + esc("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
            continue
        if line.startswith(">"):
            flush()
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i][1:].lstrip(" ") if lines[i] != ">" else "")
                i += 1
            out.append("<blockquote>" + markdown("\n".join(q)) + "</blockquote>")
            continue
        m = re.match(r"(#{1,6})\s+(.*)", line)
        if m:
            flush()
            n = len(m[1])
            out.append(f"<h{n}>{inline(m[2].strip())}</h{n}>")
        elif re.match(r"\s*-{3,}\s*$", line):
            flush()
            out.append("<hr>")
        elif not line.strip():
            flush()
        else:
            para.append(line)
        i += 1
    flush()
    s = "\n".join(out)
    s = re.sub(r"<iframe(?![^>]*loading=)", '<iframe loading="lazy"', s)
    return s


# ---------------------------------------------------------------- content
def read_entry(path):
    raw = open(path, encoding="utf-8").read()
    _, head, body = raw.split("---\n", 2)
    meta = {}
    for line in head.strip().split("\n"):
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    year, slug = meta["date"][:4], os.path.basename(path)[11:-3]
    return {
        "title": meta["title"], "date": meta["date"], "approx": "date-approx" in meta,
        "sections": meta.get("sections", "").split(), "tags": meta.get("tags", "").split(),
        "url": f"/archive/{year}/{slug}/", "body": body,
        "summary": meta.get("summary", ""),
        "video": meta.get("video", ""),
        "code": meta.get("code", ""),
        "download": meta.get("download", ""),
        "download_mac": meta.get("download_mac", ""),
        "download_windows": meta.get("download_windows", ""),
        "download_source": meta.get("download_source", ""),
        "launch": meta.get("launch", ""),
        "launch_label": meta.get("launch_label", ""),
        "code_label": meta.get("code_label", ""),
        "image": (re.search(r"!\[[^\]]*\]\((/media/[^)\s]+)\)", body) or [None, None])[1],
    }


def kind(e):
    for t in e["tags"] + e["sections"]:
        if t in KIND:
            return KIND[t]
    return "news"


def nice_date(e):
    y, m, d = e["date"].split("-")
    if e["approx"]:
        return y
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


# ---------------------------------------------------------------- html
def rel(url, depth):
    """Turn a site-absolute url (/music/) into a relative one for this page."""
    if not url.startswith("/") or url.startswith("//"):
        return url
    prefix = "../" * depth or "./"
    path = url[1:]
    if LOCAL and (path == "" or path.endswith("/")):
        path += "index.html"
    return prefix + path


def page(title, body, depth, current=None, description=""):
    nav = " ".join(
        f'<a href="/{k}/"{" aria-current=page" if k == current else ""}>{label}</a>' for k, label in NAV)
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description or TAGLINE)}">
<link rel="stylesheet" href="/style.css?v={CSS_VERSION}">
</head>
<body>
<header class="site">
  <div class="brand"><a class="name" href="/">{SITE}</a><span class="tagline">{TAGLINE}</span></div>
  <nav>{nav}</nav>
</header>
<main>
{body}
</main>
<footer class="site">
  <a href="/">{SITE}</a> · <a href="https://www.ixi-audio.net">ixi-audio.net</a>
</footer>
</body>
</html>
"""
    doc = external_tabs(doc, ("enrike.ixi-audio.net", "enrike.github.io"))
    if depth is None:  # 404 page: served at any path, keep absolute links
        return doc
    return re.sub(r'(href|src)="(/[^"]*)"', lambda m: f'{m[1]}="{rel(m[2], depth)}"', doc)


def chip(k):
    return f'<span class="kind k-{k}">{k}</span>' if k else ""


def video_link(e):
    return f'<a href="{esc(e["video"])}">Video demo</a>' if e["video"] else ""


def download_target(url):
    host = urlsplit(url).hostname
    return (' target="_blank" rel="noopener noreferrer"'
            if host and host not in ("enrike.ixi-audio.net", "enrike.github.io") else "")


def app_links(e):
    links = []
    if e["launch"]:
        label = e["launch_label"] or "Open online"
        links.append(f'<a href="{esc(e["launch"])}">{esc(label)}</a>')
    if e["download"]:
        links.append(f'<a href="{esc(e["download"])}"{download_target(e["download"])}>Download</a>')
    for key, label in (("download_mac", "macOS"), ("download_windows", "Windows"),
                       ("download_source", "Source ZIP")):
        if e[key]:
            links.append(f'<a href="{esc(e[key])}"{download_target(e[key])}>{label}</a>')
    if e["video"]:
        links.append(video_link(e))
    if e["code"]:
        label = e["code_label"] or re.sub(r"^https?://", "", e["code"])
        links.append(f'<a href="{esc(e["code"])}">{esc(label)}</a>')
    return f'<p>{" | ".join(links)}</p>\n' if links else ""


def entry_list(entries, show_kind=True, thumbs=False):
    out, year = [], None
    for e in entries:
        y = e["date"][:4]
        if y != year:
            if year:
                out.append("</ol></section>")
            out.append(f'<section class="year"><h2 id="y{y}">{y}</h2><ol class="list{" thumbs" if thumbs else ""}">')
            year = y
        d = "" if e["approx"] else f'{int(e["date"][8:10])} {MONTHS[int(e["date"][5:7]) - 1][:3]}'
        k = kind(e)
        out.append(f'<li data-kind="{k}"><time datetime="{e["date"]}">{d}</time>'
                   + (f'<div class="name"><a href="{e["url"]}">{esc(e["title"])}</a>'
                      f'<div class="summary">{esc(e["summary"])}'
                      + (f' · {video_link(e)}' if e["video"] else "") + "</div></div>"
                      if not show_kind and e["summary"] else f'<a href="{e["url"]}">{esc(e["title"])}</a>')
                   + (chip(k) if show_kind else "")
                   + ((f'<a class="thumb" href="{e["url"]}" tabindex="-1" aria-hidden="true">'
                       f'<img src="{e["image"]}" alt="" loading="lazy"></a>' if e["image"] else "<span></span>")
                      if thumbs else "") + "</li>")
    out.append("</ol></section>")
    return "\n".join(out)


FILTER_JS = """<script>
// Events filter: show only one kind of entry.
{
  const bar = document.querySelector('.filters');
  bar.addEventListener('click', ev => {
    const b = ev.target.closest('button');
    if (!b) return;
    const k = b.dataset.k;
    bar.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
    document.querySelectorAll('.list li').forEach(li => li.hidden = k && li.dataset.kind !== k);
    document.querySelectorAll('section.year').forEach(s =>
      s.hidden = !s.querySelector('li:not([hidden])'));
  });
}
</script>"""


def blocks(text):
    """:::name ... ::: -> <div class="name"> ... </div>"""
    parts, pos = [], 0
    for m in re.finditer(r"(?ms)^:::(\w+)\n(.*?)^:::\s*$", text):
        parts.append(markdown(text[pos:m.start()]))
        inner = markdown(m[2])
        if "<h4" in inner:  # group each "#### title" with what follows it
            head, *items = re.split(r"(?=<h4)", inner)
            inner = head + '<div class="items">' + "".join(
                f'<div class="item">{it}</div>' for it in items) + "</div>"
        parts.append(f'<div class="{m[1]}">\n{inner}\n</div>')
        pos = m.end()
    parts.append(markdown(text[pos:]))
    return "\n".join(p for p in parts if p.strip())


def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


def build():
    edir = os.path.join(CONTENT, "entries")
    entries = [read_entry(os.path.join(edir, f)) for f in os.listdir(edir) if f.endswith(".md")]
    entries.sort(key=lambda e: (e["date"], e["title"]), reverse=True)

    # entry pages are regenerated from scratch every time
    shutil.rmtree(os.path.join(ROOT, "archive"), ignore_errors=True)

    # entry pages
    for e in entries:
        home_sec = e["sections"][0] if e["sections"] else "events"
        meta = f'<time datetime="{e["date"]}">{nice_date(e)}</time> {chip(kind(e))}'
        back = f'<p class="back"><a href="/{home_sec}/">← {home_sec}</a></p>'
        body = (back.replace('class="back"', 'class="back top"') +
                f'<article class="entry">\n<p class="meta">{meta}</p>\n<h1>{esc(e["title"])}</h1>\n'
                f'<div class="text">\n{app_links(e)}{markdown(e["body"])}\n</div>\n</article>\n'
                + back)
        write(e["url"][1:] + "index.html", page(f'{e["title"]} — {SITE}', body, 3, home_sec))

    # Keep old archive URLs working after correcting the dates of these entries.
    moved_entries = [
        ("2016", "2015", "exposicion-del-grupo-de-investigacion-ikersoinu-en-malaga"),
        ("2016", "2015", "ecoiconoclastas-huarte-irunea-31-07-13-09"),
        ("2011", "2008", "performance-at-arteleku"),
        ("2011", "2008", "concert-29th-of-may-in-madrid"),
        ("2011", "2008", "loops-shown-executables-exhibition-in-sevilla"),
        ("2011", "2013", "instalacion-pensar-en-silencio-actuar-con-ruido-en"),
        ("2011", "2008", "video-from-performance-at-arteleku"),
        ("2018", "2019", "gertrude-noise-meeting"),
        ("2011", "2010", "workshop-hacktion-in-saint-etiene-higher-school-of-art-and"),
        ("2011", "2010", "workshop-in-rome"),
    ]
    for old_year, new_year, slug in moved_entries:
        target = rel(f"/archive/{new_year}/{slug}/", 3)
        write(f"archive/{old_year}/{slug}/index.html",
              '<!DOCTYPE html><meta charset="utf-8"><title>Moved</title>'
              f'<meta http-equiv="refresh" content="0; url={esc(target)}">'
              f'<a href="{esc(target)}">Continue to the corrected entry</a>')

    # Keep both the previous archive paths and TiddlyWiki titles for merged entries.
    merged_entries = [
        ("2013", "bime-hackday-talk", "conferencia-bime-hackday"),
        ("2014", "concierto-astro-artian", "concert-astro-artian-14-07-2014"),
        ("2016", "azunak-la-verbena-electronica-en-el-festi-explora-el-sabado", "explora-festival-bilbao"),
    ]
    for year, old_slug, new_slug in merged_entries:
        target = rel(f"/archive/{year}/{new_slug}/", 3)
        write(f"archive/{year}/{old_slug}/index.html",
              '<!DOCTYPE html><meta charset="utf-8"><title>Moved</title>'
              f'<meta http-equiv="refresh" content="0; url={esc(target)}">'
              f'<a href="{esc(target)}">Continue to the merged entry</a>')

    # list pages
    events = [e for e in entries if not e["sections"] or "events" in e["sections"]]
    present = {kind(e) for e in events}
    buttons = '<button data-k="" aria-pressed="true">all</button>' + "".join(
        f'<button data-k="{k}" class="k-{k}" aria-pressed="false">{k}</button>' for k in FILTERS if k in present)
    write("events/index.html", page(
        f"Events — {SITE}",
        f'<h1 class="page">Events</h1>\n<div class="filters" role="group" aria-label="Filter">{buttons}</div>\n'
        + entry_list(events) + "\n" + FILTER_JS, 1, "events"))
    # the old Timeline address now goes to Events
    write("timeline/index.html", '<!DOCTYPE html><meta charset="utf-8"><title>Events</title>'
          f'<meta http-equiv="refresh" content="0; url={rel("/events/", 1)}">'
          f'<a href="{rel("/events/", 1)}">Events</a>')
    for key, label in NAV[1:]:
        sel = [e for e in entries if key in e["sections"]]
        write(f"{key}/index.html", page(f"{label} — {SITE}",
                                        f'<h1 class="page">{label}</h1>\n' + entry_list(sel, show_kind=False, thumbs=key == "software"),
                                        1, key))

    # home
    home = open(os.path.join(CONTENT, "home.md"), encoding="utf-8").read()
    script = """<script>
// Old TiddlyWiki links (#Some%20title) -> new page
if (location.hash.length > 1) fetch('redirects.json').then(r => r.json()).then(m => {
  const t = decodeURIComponent(location.hash.slice(1)).replace(/^\\[\\[|\\]\\]$/g, '');
  const u = m[t] || m[t.split(':')[0]];
  if (u) location.replace(u.slice(1));
}).catch(() => {});
</script>"""
    write("index.html", page(f"{SITE} — {TAGLINE}", f'<div class="home">\n{blocks(home)}\n</div>\n{script}', 0))
    write("404.html", page(f"Not found — {SITE}",
                           '<h1 class="page">Not found</h1><p>This page does not exist. '
                           'Try <a href="/events/">Events</a> or the sections above.</p>', None))
    redirects = {e["title"]: e["url"] for e in entries}
    redirects.update({old: redirects[new] for old, new in OLD_TITLES.items() if new in redirects})
    write("redirects.json", json.dumps(redirects, ensure_ascii=False, indent=0))
    print(f"built {len(entries)} entries" + (" (local mode)" if LOCAL else ""))


if __name__ == "__main__":
    build()
