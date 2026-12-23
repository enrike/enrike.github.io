# enrike.github.io

Personal page — https://enrike.ixi-audio.net

Plain static HTML. No database, no server code.

- `content/entries/*.md` — one file per entry (title, date, sections, tags + text).
  `sections` puts it in Music / Installations / Publications / Software;
  entries with no `sections` (concerts, talks, news), or with `events` explicitly included, appear in Events.
- `content/home.md` — the front page (Next, About, music selection).
  `:::next` and `:::about` mark the two boxes at the top.
- `media/` — web-sized images used by the entries.
- `style.css` — the whole design.
- `tools/build.py` — regenerates all the HTML (entry pages go in `archive/`): `python3 tools/build.py`
- `tools/migrate.py` — one-off conversion from the old TiddlyWiki (kept for reference).

`phd.html` and `stuff.html` are separate TiddlyWikis and are not touched.
