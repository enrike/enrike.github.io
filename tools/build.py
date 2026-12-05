#!/usr/bin/env python3
"""Build the static site from content/ into plain HTML files.

    python3 tools/build.py            # normal build (links like music/)
    python3 tools/build.py --local    # links point at .../index.html, so the
                                      # site can be browsed from disk

No dependencies. Generated: index.html, 404.html, redirects.json and the
folders recent/ music/ installations/ publications/ software/ and one folder per year.
"""
import html, json, os, re, shutil, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
LOCAL = "--local" in sys.argv

SITE = "enrike hurtado"
TAGLINE = "making rules to make music"
NAV = [("recent", "Recent"), ("music", "Music"), ("installations", "Installations"),
       ("publications", "Publications"), ("software", "Software")]
KIND = {"concert": "concert", "conference": "talk", "music": "music",
        "installations": "installation", "publications": "publication", "software": "software"}
MONTHS = "January February March April May June July August September October November December".split()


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
        while url and url[-1] in ".,;:)!?»”\"'":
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
        "url": f"/{year}/{slug}/", "body": body,
    }


def kind(e):
    for t in e["tags"] + e["sections"]:
        if t in KIND:
            return KIND[t]
    return ""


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
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="site">
  <a class="name" href="/">{SITE}</a>
  <span class="tagline">{TAGLINE}</span>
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
    if depth is None:  # 404 page: served at any path, keep absolute links
        return doc
    return re.sub(r'(href|src)="(/[^"]*)"', lambda m: f'{m[1]}="{rel(m[2], depth)}"', doc)


def entry_list(entries, show_kind=True, by_year=True):
    out, year = [], None
    for e in entries:
        y = e["date"][:4]
        if by_year and y != year:
            if year:
                out.append("</ol>")
            out.append(f'<h2 class="year" id="y{y}">{y}</h2><ol class="list">')
            year = y
        elif not out:
            out.append('<ol class="list">')
        d = "" if e["approx"] else f'{int(e["date"][8:10])} {MONTHS[int(e["date"][5:7]) - 1][:3]}'
        if not by_year:
            d = (d + " " if d else "") + y
        k = kind(e)
        out.append(f'<li><time datetime="{e["date"]}">{d}</time>'
                   f'<a href="{e["url"]}">{esc(e["title"])}</a>'
                   + (f'<span class="kind">{k}</span>' if show_kind and k else "") + "</li>")
    out.append("</ol>")
    return "\n".join(out)


def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


def build():
    edir = os.path.join(CONTENT, "entries")
    entries = [read_entry(os.path.join(edir, f)) for f in os.listdir(edir) if f.endswith(".md")]
    entries.sort(key=lambda e: (e["date"], e["title"]), reverse=True)

    # clean previously generated year folders
    for d in os.listdir(ROOT):
        if re.fullmatch(r"(19|20)\d\d", d):
            shutil.rmtree(os.path.join(ROOT, d))

    # entry pages
    for e in entries:
        secs = " · ".join(f'<a href="/{s}/">{s}</a>' for s in e["sections"])
        k = kind(e)
        meta = f'<time datetime="{e["date"]}">{nice_date(e)}</time>'
        if secs:
            meta += f" · {secs}"
        elif k:
            meta += f" · {k}"
        body = (f'<article class="entry">\n<p class="meta">{meta}</p>\n<h1>{esc(e["title"])}</h1>\n'
                f'{markdown(e["body"])}\n</article>\n'
                f'<p class="back"><a href="/{e["sections"][0] if e["sections"] else "recent"}/">← '
                f'{e["sections"][0] if e["sections"] else "recent"}</a></p>')
        write(e["url"][1:] + "index.html", page(f'{e["title"]} — {SITE}', body, 2,
                                                e["sections"][0] if e["sections"] else "recent"))

    # list pages
    write("recent/index.html", page(f"Recent — {SITE}",
                                     "<h1 class=\"page\">Recent</h1>\n" + entry_list(entries), 1, "recent"))
    for key, label in NAV[1:]:
        sel = [e for e in entries if key in e["sections"]]
        write(f"{key}/index.html", page(f"{label} — {SITE}",
                                        f'<h1 class="page">{label}</h1>\n' + entry_list(sel, show_kind=False),
                                        1, key))

    # home
    home = open(os.path.join(CONTENT, "home.md"), encoding="utf-8").read()
    latest = ('<section class="latest"><h2>Latest</h2>\n' + entry_list(entries[:6], by_year=False) +
              '\n<p class="more"><a href="/recent/">all entries →</a></p></section>')
    parts = home.split("{{latest}}")
    body = markdown(parts[0]) + (latest + markdown(parts[1]) if len(parts) > 1 else "")
    script = """<script>
// Old TiddlyWiki links (#Some%20title) -> new page
if (location.hash.length > 1) fetch('redirects.json').then(r => r.json()).then(m => {
  const t = decodeURIComponent(location.hash.slice(1)).replace(/^\\[\\[|\\]\\]$/g, '');
  const u = m[t] || m[t.split(':')[0]];
  if (u) location.replace(u.slice(1));
}).catch(() => {});
</script>"""
    write("index.html", page(f"{SITE} — {TAGLINE}", f'<div class="home">{body}</div>\n{script}', 0))
    write("404.html", page(f"Not found — {SITE}",
                           '<h1 class="page">Not found</h1><p>This page does not exist. '
                           'Try <a href="/recent/">the list of all entries</a>.</p>', None))
    write("redirects.json", json.dumps({e["title"]: e["url"] for e in entries}, ensure_ascii=False, indent=0))
    print(f"built {len(entries)} entries" + (" (local mode)" if LOCAL else ""))


if __name__ == "__main__":
    build()
