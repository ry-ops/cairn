"""Build Cairn's GitHub Pages site: python3 site/build.py [OUTDIR] (default: _site).

Standard library only, so the Pages workflow needs nothing but Python. It writes:

- index.html, the landing page. Its words come from README.md (tagline, every section, the
  install steps, the keys and the MCP tool table) and its pictures and numbers from the app's own
  source: the cover presets and their colorways, the kraft editions, the stickers, the merit
  badges and the sample vault that Cairn's browser preview ships with. site/source.py reads them
  and fails the build when something it reads goes missing.
- releases/index.html: every version in CHANGELOG.md, with the date it reached main (from git),
  and feed.xml, an Atom feed of the same.
- One JSON-LD @graph per page, llms.txt, llms-full.txt, cairn.json, site.webmanifest,
  sitemap.xml, robots.txt, 404.html, the ry-ops mark as favicon and the social card (og.png).

python3 site/build.py --og redraws site/og.png from site/art.py (with rsvg-convert, or librsvg
through ctypes where the binary isn't installed) and stamps site/og.json with what it shows;
site/test_site.py fails when the stamp is out of date. site/PLAYBOOK.md says how the site is put
together and what every ry-ops project site must match.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import art  # noqa: E402
import source as S  # noqa: E402

NAME = "Cairn"
SLUG = "ry-ops/cairn"
SITE = "https://ry-ops.github.io/cairn/"
REPO = "https://github.com/ry-ops/cairn"
BLOB = REPO + "/blob/main/"
TREE = REPO + "/tree/main/"
LATEST = REPO + "/releases/latest"
BRAND = "ry-ops"
BRAND_URL = "https://ry-ops.dev"
TITLE = "Cairn: a markdown notebook app for the Mac, made like a pocket memo book"
STAR = art.STAR

# Each README section, the question it answers on the site, and its anchor. A README section that
# isn't listed here fails the build, so a new section can't silently go missing from the site.
QUESTIONS = {
    "Install": ("install", "How do I install Cairn?"),
    "The editor": ("editor", "What is writing in Cairn like?"),
    "Paper and type": ("paper", "Which paper and type can I choose?"),
    "Your shelf": ("shelf", "How do I keep my notebooks in order?"),
    "Covers worth looking at": ("covers", "What do Cairn's covers look like?"),
    "Notebook mode": ("notebook-mode", "What is notebook mode?"),
    "Links and search": ("links", "How do links and search work?"),
    "Stickers and merit badges": ("stickers", "What are the stickers and merit badges?"),
    "A vault that sets itself up": ("vault", "Where does Cairn keep my notes?"),
    "Claude can read it": ("claude", "Can Claude read my Cairn notes?"),
    "Keys": ("keys", "What are Cairn's keyboard shortcuts?"),
    "Your files": ("files", "What's in a Cairn vault folder?"),
    "Develop": ("develop", "How do I build Cairn myself?"),
    "Releases": ("releases", "How does a new version of Cairn come out?"),
    "License": ("license", "What license is Cairn under?"),
}

# FAQ answers are README passages, word for word (site/test_site.py checks each one), so the FAQ
# can't promise more than the README does.
FAQ = [
    ("How do you pronounce Cairn?", "**Cairn** is pronounced ***KARN***. It's named for the stacks of stones that mark a trail."),
    ("Where are my notes stored?", "Every page is a plain `.md` file in a folder you choose, so your notes are yours: open them in any editor, back them up anywhere, keep them forever."),
    ("Does Cairn send my notes to a server?", "Your notes are files in that folder and never leave your Mac unless you put the folder somewhere that syncs. Cairn has no account, no server and no sync service of its own."),
    ("Can I use Cairn on more than one Mac?", "**iCloud Drive, if you want it:** a vault in iCloud Drive is backed up and on your other Macs. A vault anywhere else can keep a one-way backup copy in iCloud Drive/Cairn Backup: vault card → *Backup…*."),
    ("Which Macs does Cairn run on?", "Cairn is a Mac app, built for Apple silicon and Intel Macs."),
    ("Why does macOS block Cairn the first time I open it?", "That's expected for an app that isn't notarized by Apple yet. Allow it in **System Settings → Privacy & Security → Open Anyway**."),
    ("How does Cairn update?", "From 0.18.0, Cairn checks for a new release when it opens, and from **Cairn → Check for Updates…**. *Update and Restart* downloads it, checks its signature against Cairn's updater key, swaps it in and reopens."),
    ("Can Claude change or delete my notes?", "**It only adds; it can't edit or delete anything.**"),
    ("Do Cairn's links work in Obsidian?", "**The links stay plain text**: the same `[[…]]` that Obsidian and other tools read."),
    ("Does the search index add files to my vault?", "The index is SQLite FTS5, kept in memory, so it never touches your vault."),
    ("Do the covers keep moving while I write?", "It plays its motion as it arrives (washes laid down, the pen drawing, ink landing in register, a sun rising), then holds still. Nothing moves while you write."),
    ("What license is Cairn under?", "[MIT](LICENSE). Rock Salt is licensed under Apache-2.0 and bundled through Fontsource."),
]


# --- Markdown ------------------------------------------------------------------------------------

ITALIC = r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"


def _link(url: str, depth: int) -> str:
    up = "../" * depth
    if url.startswith(("http://", "https://")):
        return url
    if url == "CHANGELOG.md":
        return up + "releases/"
    if url.startswith("#"):
        ids = {a for a, _ in QUESTIONS.values()}
        return (up + url) if url[1:] in ids else BLOB + "README.md" + url
    path = url.split("#")[0]
    return (TREE if (ROOT / path).is_dir() else BLOB) + url


def inline(md: str, depth: int = 0) -> str:
    """Inline Markdown to HTML: code spans, bold, italics and links. Everything else is escaped."""
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, md)
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(ITALIC, r"<em>\1</em>", s)
    s = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: f'<a href="{html.escape(_link(html.unescape(m.group(2)), depth))}">{m.group(1)}</a>',
        s,
    )
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)


def plain(md: str) -> str:
    """Markdown to plain text, for JSON-LD, llms.txt and meta tags."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = s.replace("***", "").replace("**", "").replace("`", "")
    s = re.sub(ITALIC, r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def _list(lines: list[str], depth: int) -> str:
    """A (possibly nested) Markdown list: items start with '- ' or 'N. ' at the first line's
    indent; deeper lines, and indented paragraphs after a blank line, belong to the item."""
    ind = len(lines[0]) - len(lines[0].lstrip())
    tag = "ol" if re.match(r"\s*\d+\. ", lines[0]) else "ul"
    items: list[list[str]] = []
    for line in lines:
        m = re.match(rf"^ {{{ind}}}(?:- |\d+\. )(.*)$", line)
        if m and (len(line) - len(line.lstrip())) == ind:
            items.append([m.group(1)])
        else:
            items[-1].append(line)
    out = []
    for it in items:
        head, rest = it[0], it[1:]
        sub = [x for x in rest]
        while sub and not sub[-1].strip():
            sub.pop()
        body = f"<span>{inline(head, depth)}</span>"
        if sub:
            body += blocks("\n".join(x[ind + 2 :] if x.strip() else "" for x in sub), depth)
        out.append(f"<li>{body}</li>")
    return f'<{tag} class="list">' + "".join(out) + f"</{tag}>"


def blocks(md: str, depth: int = 0) -> str:
    """Block Markdown to HTML: paragraphs, nested lists, tables, notes and fenced code. Pictures
    and rules are left out: the site draws its own."""
    lines, out, i = md.strip("\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.strip() == "---" or line.lstrip().startswith(("<img", "<p", "</p")):
            i += 1
        elif line.startswith("```"):
            lang, j = line[3:].strip(), i + 1
            while not lines[j].startswith("```"):
                j += 1
            code = html.escape("\n".join(lines[i + 1 : j]))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            i = j + 1
        elif line.startswith("> "):
            j = i
            while j < len(lines) and lines[j].startswith(">"):
                j += 1
            inner = "\n".join(x[2:] if x.startswith("> ") else x[1:] for x in lines[i:j])
            kind = re.match(r"\[!(\w+)\]\n", inner)
            if kind:
                inner = inner[kind.end() :]
            out.append(f'<div class="warn" role="note">{blocks(inner, depth)}</div>')
            i = j
        elif line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(md_table(S.table("\n".join(lines[i:j])), depth))
            i = j
        elif re.match(r"(- |\d+\. )", line):
            j = i + 1
            while j < len(lines) and (re.match(r"(\s+\S|- |\d+\. )", lines[j]) or (not lines[j].strip() and j + 1 < len(lines) and lines[j + 1].startswith("  "))):
                j += 1
            out.append(_list(lines[i:j], depth))
            i = j
        else:
            j = i
            while j < len(lines) and lines[j].strip() and not re.match(r"(```|- |\d+\. |> |\|)", lines[j]):
                j += 1
            out.append(f"<p>{inline(' '.join(lines[i:j]), depth)}</p>")
            i = j
    return "\n".join(out)


def md_table(rows: list[list[str]], depth: int = 0, cls: str = "tbl stack") -> str:
    head = "".join(f'<th scope="col">{inline(c, depth)}</th>' for c in rows[0])
    body = "".join(
        "<tr>" + f'<th scope="row">{_keys(inline(r[0].replace(chr(92) + "|", "|"), depth))}</th>'
        + "".join(f"<td>{inline(c, depth)}</td>" for c in r[1:]) + "</tr>"
        for r in rows[1:]
    )
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


KEY = re.compile(r"(⌥⌘←|⌥⌘→|⇧⌘[A-Z]|⌘[A-Z0-9\\↩]|⌘-click|Esc)")


def _keys(h: str) -> str:
    """Wrap key combinations in <kbd> (outside tags and code)."""
    parts = re.split(r"(<[^>]+>)", h)
    depth = 0
    for i, p in enumerate(parts):
        if p.startswith("<code"):
            depth += 1
        elif p.startswith("</code"):
            depth -= 1
        elif not p.startswith("<") and not depth:
            parts[i] = KEY.sub(r"<kbd>\1</kbd>", p)
    return "".join(parts)


def clean(md: str) -> str:
    """A README section without its pictures (the site draws its own)."""
    return re.sub(r"^<(?:img|p)[^\n]*\n?", "", md.strip(), flags=re.M).strip()


def split_answer(md: str) -> tuple[str, str]:
    """A section's answer (its first paragraph, or its first bullet when it opens with a list)
    and the rest. The answer goes straight under the question, for answer engines."""
    body = re.sub(r"^<(?:img|p)[^\n]*\n?", "", md.strip(), flags=re.M).strip()
    first = body.split("\n\n")[0]
    if first.startswith("- "):
        lines = body.split("\n")
        j = 1
        while j < len(lines) and lines[j].startswith("  "):
            j += 1
        return lines[0][2:], "\n".join(lines[j:])
    return first, body[len(first) :]


# --- Shared page parts -----------------------------------------------------------------------------

CSS = (HERE / "style.css").read_text()
FONT = "fonts/schibsted-grotesk-latin-wght-normal.woff2"
ORG_ID = SITE + "#ry-ops"
ORG = {
    "@type": "Organization", "@id": ORG_ID, "name": BRAND, "url": BRAND_URL,
    "logo": {"@type": "ImageObject", "url": SITE + "ry-ops.png", "width": 512, "height": 512},
    "sameAs": ["https://github.com/ry-ops"],
}  # fmt: skip
# Applies a saved theme and the saved pause before first paint. It is the page's only inline
# script, and the Content-Security-Policy allows exactly it, by hash.
THEME_JS = (
    'try{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t;'
    'if(localStorage.getItem("motion")==="off")document.documentElement.classList.add("still")}catch(e){}'
    'document.documentElement.classList.add("js")'
)


def csp() -> str:
    digest = base64.b64encode(hashlib.sha256(THEME_JS.encode()).digest()).decode()
    return (
        f"default-src 'self'; script-src 'self' 'sha256-{digest}'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src https://api.github.com; object-src 'none'; frame-src 'none'; "
        "base-uri 'self'; form-action 'none'"
    )


def ld_script(graph: list[dict]) -> str:
    blob = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return '<script type="application/ld+json">' + blob.replace("</", "<\\/") + "</script>"


def head(*, title: str, desc: str, url: str, depth: int, graph: list[dict], robots: str = "") -> str:
    up = "../" * depth
    css = CSS.replace("url(fonts/", f"url({up}fonts/")
    robots = robots or "index, follow, max-image-preview:large, max-snippet:-1"
    alt = OG_ALT
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp()}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="{BRAND}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f2f0e9">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#181715">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME} by {BRAND}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(alt)}">
<meta property="og:logo" content="{SITE}ry-ops.png">
<meta property="article:author" content="{BRAND_URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{SITE}og.png">
<meta name="twitter:image:alt" content="{html.escape(alt)}">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}ry-ops.png">
<link rel="manifest" href="{up}site.webmanifest">
<link rel="author" href="{BRAND_URL}">
<link rel="alternate" type="application/atom+xml" title="Cairn releases" href="{up}feed.xml">
<link rel="alternate" type="text/plain" title="llms.txt" href="{up}llms.txt">
<link rel="alternate" type="application/json" title="Cairn, as JSON" href="{up}cairn.json">
<link rel="preload" href="{up}{FONT}" as="font" type="font/woff2" crossorigin>
<script>{THEME_JS}</script>
{ld_script(graph)}
<style>{css}</style>
<script src="{up}site.js" defer></script>
</head>"""


NAV = [
    ("#install", "Install", False),
    ("#covers", "Covers", True),
    ("#notebook-mode", "Notebook mode", True),
    ("#claude", "Claude", True),
    ("releases/", "Releases", False),
    ("#faq", "FAQ", False),
]


def header(depth: int) -> str:
    out = []
    for href, label, opt in NAV:
        cur = ""
        if depth:
            href, cur = ("./", ' aria-current="page"') if href == "releases/" else ("../" + href, "")
        out.append(f'<li{" class=opt" if opt else ""}><a href="{href}"{cur}>{label}</a></li>')
    home = "../" if depth else "./"
    return f"""<body>
<a class="skip" href="#main">Skip to content</a>
{art.DEFS}
<header class="top">
<div class="wrap">
<a class="by" href="{BRAND_URL}" title="ry-ops.dev">{art.ryops("mark", "ry-ops")}</a>
<span class="sep" aria-hidden="true">/</span>
<a class="brand" href="{home}">{cairn_logo()}<span>{NAME}</span></a>
<nav aria-label="Main"><ul>
{chr(10).join(out)}
</ul></nav>
<a class="star" href="{REPO}" title="Star {NAME} on GitHub">{STAR}<span class="w">Star</span><span class="n" data-stars="{SLUG}"></span></a>
<button class="toggle" type="button" aria-label="Dark theme" aria-pressed="false">{art.SUN}{art.MOON}</button>
</div>
</header>"""


def cairn_logo() -> str:
    return f'<svg class="logo" viewBox="-4 4 48 62" aria-hidden="true" focusable="false"><g fill="currentColor">{art.still_cairn()}</g></svg>'


def share(url: str, text: str) -> str:
    """Plain share-intent links: no third-party scripts, nothing loads until someone clicks."""
    u, t = quote(url, safe=""), quote(text, safe="")
    links = [
        ("X", f"https://x.com/intent/tweet?text={t}&url={u}"),
        ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={u}"),
        ("Bluesky", f"https://bsky.app/intent/compose?text={t}%20{u}"),
        ("Hacker News", f"https://news.ycombinator.com/submitlink?u={u}&t={t}"),
        ("Reddit", f"https://www.reddit.com/submit?url={u}&title={t}"),
    ]
    a = "".join(
        f'<a href="{html.escape(h)}" target="_blank" rel="noopener noreferrer">{n}<span class="sr"> (opens in a new tab)</span></a>'
        for n, h in links
    )
    return (
        f'<aside class="share" aria-label="Share this page"><span class="lbl">Share</span>{a}'
        f'<button class="copylink" type="button" data-url="{url}">Copy link</button>'
        f'<button class="native" type="button" data-url="{url}">Share…</button>'
        f'<a class="star" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></aside>'
    )


def footer(depth: int, url: str = SITE, text: str = TITLE) -> str:
    up = "../" * depth
    ver = S.version()
    app = [
        ("Download for Mac", LATEST),
        ("What's new", up + "releases/"),
        ("Release feed", up + "feed.xml"),
        ("Design guide", BLOB + "docs/design/cairn-specimen.html"),
        ("Issues", REPO + "/issues"),
    ]
    project = [
        ("Source on GitHub", REPO),
        ("Changelog", BLOB + "CHANGELOG.md"),
        ("License (MIT)", BLOB + "LICENSE"),
        ("Model Context Protocol", "https://modelcontextprotocol.io"),
    ]
    machine = [
        ("llms.txt", up + "llms.txt"),
        ("llms-full.txt", up + "llms-full.txt"),
        ("cairn.json", up + "cairn.json"),
        ("feed.xml", up + "feed.xml"),
        ("sitemap.xml", up + "sitemap.xml"),
    ]

    def col(title: str, links: list[tuple[str, str]]) -> str:
        lis = "".join(f'<li><a href="{h}">{t}</a></li>' for t, h in links)
        return f"<div><h2>{title}</h2><ul>{lis}</ul></div>"

    return f"""<footer>
<div class="wrap">
{share(url, text)}
<div class="cols">
<div class="me">
<a class="by big" href="{BRAND_URL}">{art.ryops("mark")}<span>ry-ops</span></a>
<p>Hi, I'm Ryan, and ry-ops is the name I make things under. I build small tools for the computers and gadgets I use and share them openly, so anyone can see how they work. Cairn is a notebook app for the Mac that looks and feels like a pocket memo book, and it keeps your notes as plain files in a folder you choose. You'll find more of my work at <a href="{BRAND_URL}">ry-ops.dev</a>.</p>
<p>This page rebuilds itself from Cairn's own instructions and code every time I make a change, so it always matches the latest version. You're looking at version {ver}. It's free for anyone to use under the MIT license.</p>
</div>
{col("Cairn", app)}
{col("Project", project)}
{col("For machines", machine)}
</div>
<p class="legal">Cairn by <a href="{BRAND_URL}">ry-ops</a>. Fonts: Schibsted Grotesk, Source Serif 4 and JetBrains Mono (SIL Open Font License), Rock Salt by Font Diner (Apache-2.0). Mac, macOS, iCloud Drive and Apple silicon are trademarks of Apple Inc.; Claude is a trademark of Anthropic. Cairn isn't affiliated with either.</p>
</div>
</footer>
</body>
</html>
"""


# --- Facts -----------------------------------------------------------------------------------------


def facts() -> list[tuple[int, str]]:
    colorways = sum(len(p["colorways"]) for p in S.presets())
    return [
        (len(S.papers()), "papers to write on"),
        (len(S.editions()), "kraft edition colors"),
        (colorways, f"printed colorways in {len(S.presets())} styles"),
        (len(S.stickers()), "die-cut stickers"),
        (len(S.badges()), "merit badges to earn"),
        (len(S.mcp_tools()), "MCP tools for Claude"),
    ]


OG_ALT = "Cairn, a markdown notebook app for the Mac, with a kraft notebook cover, No. 0001, First Cairn, and the counts of its papers, editions, colorways, stickers, badges and MCP tools."


OG_LABELS = ("papers", "edition colors", "printed colorways", "stickers")


def og_facts() -> list[tuple[int, str]]:
    """The first four facts, with labels short enough for the card's columns."""
    return [(n, short) for (n, _), short in zip(facts(), OG_LABELS)]


def og_stamp() -> dict:
    return {"facts": [[n, label] for n, label in og_facts()]}


# --- Landing page bands ----------------------------------------------------------------------------


def band(key: str, n: int, body: str, *, alt: bool = False, extra: str = "") -> str:
    aid, q = QUESTIONS[key]
    return (
        f'<section class="band{" alt" if alt else ""}" id="{aid}" aria-labelledby="{aid}-h">'
        f'<div class="wrap"><span class="run"><b>{n:03d}</b> / {html.escape(key)}</span>'
        f'<h2 id="{aid}-h">{html.escape(q)}</h2>{body}</div>{extra}</section>'
    )


def answer_and_rest(key: str) -> tuple[str, str]:
    a, rest = split_answer(S.section(key))
    return f'<p class="answer">{inline(a)}</p>', blocks(rest)


def ed(name: str) -> tuple[str, str]:
    e = S.edition(name)
    return e["stock"], e["ink"]


def hero() -> str:
    i = S.intro()
    ver = S.version()
    eds = {e["name"]: (e["stock"], e["ink"]) for e in S.editions()}
    stats = "".join(
        f'<li><b data-count="{n}">{n}</b><span>{html.escape(label)}</span></li>' for n, label in facts()
    )
    return f"""<section class="hero" aria-labelledby="top-h">
<div class="wrap">
<span class="run"><b>000</b> / Cairn {ver} for macOS</span>
<h1 id="top-h">{html.escape(i["tagline"].rstrip("."))}<em>.</em></h1>
<p class="lede">{inline(i["summary"])} {inline(i["pronounce"])}</p>
<ul class="cta">
<li><a class="btn on" href="{LATEST}">{art.DOWN}Download for Mac</a></li>
<li><a class="btn" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></li>
<li><a class="btn ghost" href="releases/">What's new in {ver}</a></li>
</ul>
<figure class="heroart scene" data-scene>
{art.hero_wide(eds)}
{art.hero_narrow(eds)}
<button class="motion" type="button" aria-pressed="false">Pause motion</button>
</figure>
<ul class="facts">{stats}</ul>
</div>
</section>"""


def what() -> str:
    i = S.intro()
    cards = [
        ("file", "Plain files", "Every page is a plain `.md` file in a folder you choose."),
        ("mac", "Local-first", "Your notes stay on your Mac."),
        ("page", "A writer's editor", "An iA Writer-style editor at its core."),
        ("claude", "Claude can read it", "**It only adds; it can't edit or delete anything.**"),
    ]
    lis = "".join(
        f'<li style="--i:{k}"><span class="n">{k + 1:02d}</span>{art.icon(ic)}<h3>{t}</h3><p>{inline(d)}</p></li>'
        for k, (ic, t, d) in enumerate(cards)
    )
    return f"""<section class="band alt" id="what" aria-labelledby="what-h"><div class="wrap">
<span class="run"><b>001</b> / What it is</span>
<h2 id="what-h">What is Cairn?</h2>
<p class="answer lede">{inline(i["summary"])}</p>
<p class="intro">{inline(i["about"])}</p>
<ul class="cards scene" data-scene="quiet">{lis}</ul>
</div></section>"""


def install() -> str:
    steps = S.install_steps()
    sec = clean(S.section("Install"))
    first = sec.split("\n\n")[0]
    upd = re.search(r"^(\*\*Updates come to you\.\*\*.+)$", sec, re.M)
    S.need(upd, "README Install lost its Updates paragraph")
    note = sec[sec.index("> [!IMPORTANT]") :].split("\n\n")[0]
    lis = "".join(
        f'<li id="step-{k + 1}"><div><h3>{html.escape(t)}</h3><p>{inline(rest)}</p></div></li>'
        for k, (t, rest) in enumerate(steps)
    )
    body = (
        f'<p class="answer">{inline(first)}</p>'
        f'<ol class="steps">{lis}</ol>'
        f'<p class="update">{inline(upd.group(1))}</p>'
        f"{blocks(note)}"
        f'<p class="aside">{inline("Prefer to build it yourself? See [Develop](#develop).")}</p>'
    )
    return band("Install", 2, body)


def editor_scene() -> str:
    welcome = S.sample_welcome()
    first, second = welcome.split(". ", 1)
    vault = S.sample_vault()
    shelf = "".join(
        f'<li style="--s:{S.edition(b["color"])["stock"]};--k:{S.edition(b["color"])["ink"]}"><i></i>{html.escape(b["title"])}</li>'
        for b in vault[:4]
    )
    return f"""<figure class="win scene" data-scene aria-label="The Cairn window: the shelf, the notes in First Cairn, and the welcome note on graph paper, typing itself, then focus mode dims everything but the sentence being written">
<div class="win-bar" aria-hidden="true"><i></i><i></i><i></i><span>First Cairn · Welcome</span></div>
<div class="win-cols">
<ul class="col shelfcol" aria-label="Shelf">{shelf}</ul>
<ul class="col notescol" aria-label="Notes in First Cairn"><li class="on"><b>Welcome</b><span>2026-11-15</span></li></ul>
<div class="col pagecol paper-graph">
<p class="md h"># Welcome</p>
<p class="md"><span class="dimmed">{html.escape(first)}.</span> <span class="typed"><span>{html.escape(second.split(". ")[0])}.</span></span><span class="caret" aria-hidden="true"></span></p>
<p class="md dimmed">{html.escape(". ".join(second.split(". ")[1:]))}</p>
<p class="status"><span>Focus: sentence</span><span>⌘D</span><span>Saved</span></p>
</div>
</div>
<figcaption>The sample vault that Cairn's browser preview ships with: notebook No. 0001, <em>First Cairn</em>, and its welcome note.</figcaption>
</figure>"""


def editor() -> str:
    a, rest = answer_and_rest("The editor")
    return band("The editor", 3, f'<div class="split"><div>{a}{rest}</div>{editor_scene()}</div>', alt=True)


def paper() -> str:
    a, rest = answer_and_rest("Paper and type")
    names = {"graph": "Graph", "ruled": "Ruled", "dot": "Dot grid", "blank": "Blank"}
    chips = "".join(
        f'<button class="chip" type="button" data-paper="{p}" aria-pressed="{str(p == "graph").lower()}">{names.get(p, p.title())}</button>'
        for p in S.papers()
    )
    rulings = [("default", "")] + [
        (f'{p["label"]} {c["label"]}', c["ruling"]) for p in S.presets() for c in p["colorways"] if c.get("ruling")
    ]
    rchips = "".join(
        f'<button class="sw" type="button" data-ruling="{r}" aria-pressed="{str(not r).lower()}" title="{html.escape(n)}" style="--c:{r or "var(--rulec)"}"><span class="sr">{html.escape(n)}</span></button>'
        for n, r in rulings
    )
    welcome = S.sample_welcome().split(". ")
    demo = f"""<div class="paperdemo scene" data-scene>
<div class="toolbar" role="group" aria-label="Paper">{chips}</div>
<div class="toolbar" role="group" aria-label="Type"><button class="chip" type="button" data-face="type" aria-pressed="true">Typewriter</button><button class="chip" type="button" data-face="hand" aria-pressed="false">Rock Salt</button><span class="lbl">Ruling ink</span>{rchips}</div>
<div class="sheet paper-graph" data-p="graph" aria-label="A page of graph paper with the welcome note">
<p class="h"># Welcome</p>
<p class="w"><span>{html.escape(welcome[0])}.</span></p>
<p>{html.escape(welcome[1])}. {html.escape(welcome[2])}.</p>
</div>
<pre class="yml"><code><span class="d"># a page's frontmatter</span>
paper: <b data-out="paper">graph</b>
<span class="d"># notebook.yml</span>
ruling: <b data-out="ruling">none</b></code></pre>
</div>"""
    return band("Paper and type", 4, f'<div class="split"><div>{a}{rest}</div>{demo}</div>')


def shelf() -> str:
    a, rest = answer_and_rest("Your shelf")
    vault = S.sample_vault()
    books = [(S.edition(b["color"])["stock"], S.edition(b["color"])["ink"], b["edition"], b["title"]) for b in vault]
    pick = [books[0], books[1], books[2], books[16], books[17], books[3]]
    pic = f'<figure class="routeart scene" data-scene>{art.shelf(pick)}{art.shelf(pick, narrow=True)}</figure>'
    return band("Your shelf", 5, f"{a}{pic}{rest}", alt=True)


def covers() -> str:
    """One notebook, No. 0001 First Cairn, that wears every cover Cairn ships, as Change cover…
    does in the app. Kraft comes first; a style chip puts another cover on it and a colorway chip
    recolors that cover. When the band comes into view the notebook tries each style on once,
    then holds."""
    a, rest = answer_and_rest("Covers worth looking at")
    styles = dict(S.readme_styles())
    first = S.sample_vault()[0]
    S.need(first["edition"] == 1 and first["title"] == "First Cairn", "the sample vault no longer starts with No. 0001 First Cairn")
    no, title = first["edition"], first["title"]
    eds = S.editions()
    k = eds[0]
    faces = [
        f'<div class="cvface" data-face="kraft" style="--stock:{k["stock"]};--ink2c:{k["ink"]}">'
        f'{art.cover_svg("kc", no=no, title=title, label=f"{title}, No. {no:04d}, in its kraft cover, with a cairn that stacks itself")}</div>'
    ]
    kchips = "".join(
        f'<button class="chip ed" type="button" aria-pressed="{str(e["name"] == "kraft").lower()}" data-ed="{html.escape(json.dumps({"stock": e["stock"], "ink": e["ink"]}))}" style="--c:{e["stock"]}"><i></i>{html.escape(e["label"])}</button>'
        for e in eds
    )
    panels = [
        '<div class="cvpanel" data-panel="kraft"><h3>Kraft</h3>'
        "<p>Seven edition colors, an edition number and a title plate, two staples on the spine, and a cairn that stacks itself stone by stone.</p>"
        f'<div class="cw" role="group" aria-label="Kraft edition colors">{kchips}</div></div>'
    ]
    picks = [("kraft", "Kraft")]
    for n, p in enumerate(S.presets()):
        S.need(p["label"] in styles, f"README doesn't describe the {p['label']} cover style")
        cw = p["colorways"][0]
        pid = f"cv{n}"
        artsvg = art.one_shot(art.prefix_ids(art.inner(p["svg"]), pid + "a"))
        plate = S.edition(cw["plate"])
        chips = []
        for c in p["colorways"]:
            pl = S.edition(c["plate"])
            data = {"swap": c["swap"], "stock": pl["stock"], "ink": pl["ink"]}
            chips.append(
                f'<button class="chip" type="button" aria-pressed="{str(c is cw).lower()}" data-cw="{html.escape(json.dumps(data))}">{html.escape(c["label"])}</button>'
            )
        face_label = f"{title} in the {p['label']} cover, {cw['label']} colorway"
        faces.append(
            f'<div class="cvface" data-face="{p["id"]}" hidden style="--stock:{plate["stock"]};--ink2c:{plate["ink"]}">'
            f'{art.cover_svg(pid, no=no, title=title, art=artsvg, label=face_label)}'
            f"<template><svg>{artsvg}</svg></template></div>"
        )
        panels.append(
            f'<div class="cvpanel" data-panel="{p["id"]}" hidden><h3>{html.escape(p["label"])}</h3>'
            f'<p>{inline(styles[p["label"]][0].upper() + styles[p["label"]][1:])}</p>'
            f'<div class="cw" role="group" aria-label="{html.escape(p["label"])} colorways">{"".join(chips)}</div></div>'
        )
        picks.append((p["id"], p["label"]))
    style_chips = "".join(
        f'<button class="chip" type="button" aria-pressed="{str(i == 0).lower()}" data-style="{sid}">{html.escape(label)}</button>'
        for i, (sid, label) in enumerate(picks)
    )
    one = (
        '<figure class="cvone scene" data-scene>'
        f'<div class="cvbox">{"".join(faces)}</div>'
        f'<figcaption><div class="cw styles" role="group" aria-label="Cover styles">{style_chips}</div>'
        f'<div class="cvpanels">{"".join(panels)}</div></figcaption></figure>'
    )
    note = "<p class=\"aside\">One notebook trying on every cover in Cairn's source, drawn as the app draws it. It tries each style once; pick a style or a colorway to see it arrive.</p>"
    return band("Covers worth looking at", 6, f'{a}{one}{note}<div class="more">{rest}</div>')


def notebook_mode() -> str:
    a, rest = answer_and_rest("Notebook mode")
    p = next(x for x in S.presets() if x["id"] == "watercolor")
    plate = S.edition(p["colorways"][0]["plate"])
    wide = art.one_shot(art.prefix_ids(art.inner(p["svg"]), "nbw"))
    narrow = art.one_shot(art.prefix_ids(art.inner(p["svg"]), "nbn"))
    pic = (
        f'<figure class="routeart dark scene" data-scene>{art.notebook_mode(wide, (plate["stock"], plate["ink"]))}'
        f'{art.notebook_mode(narrow, (plate["stock"], plate["ink"]), narrow=True)}</figure>'
    )
    cap = '<p class="aside">The inside cover and the page say what the README\'s own picture of notebook mode says.</p>'
    return band("Notebook mode", 7, f"{a}{pic}{cap}{rest}", alt=True)


def links_scene() -> str:
    """The README's links-and-search picture (docs/readme/links-search.svg), as a live scene: the
    same notes, the same lines."""
    return """<figure class="win links scene" data-scene aria-label="In the Gear list note, typing [[Spli suggests Split Rock and completes the link; a Linked from 2 panel lists the notes that link to Split Rock; then a search for switchb finds switchbacks in three notes across two notebooks.">
<div class="win-bar" aria-hidden="true"><i></i><i></i><i></i><span>Ideas · Gear list</span></div>
<div class="lk-page paper-ruled">
<p class="md h"># Gear list</p>
<p class="md">Camped below <span class="wl"><span class="typed2">[[Spli</span><span class="done">[[Split Rock]]</span></span></p>
<ul class="suggest" aria-hidden="true"><li class="on">Split Rock <span>North Shore</span></li><li>Split Rock lighthouse <span>Ideas</span></li></ul>
<aside class="backlinks"><span class="eyebrow">Linked from 2</span><p><b>Gear list</b> …Camped below <code>[[Split Rock]]</code>…</p><p><b>Ridge loop</b> …north of <code>[[Split Rock]]</code>, the…</p></aside>
</div>
<div class="palette" aria-hidden="true"><div class="q"><span>⌘K</span><b>switchb</b></div><ul><li>Ridge loop <span>Trail Log · …up the <mark>switchb</mark>acks before sunrise…</span></li><li>Superior Hiking Trail <span>Trail Log · …endless <mark>switchb</mark>acks past Bean Lake…</span></li><li>Gooseberry Falls <span>North Shore · …stairs, not <mark>switchb</mark>acks, to the…</span></li></ul><p>3 notes in 2 notebooks</p></div>
<figcaption>The notes from the README's own picture of links and search.</figcaption>
</figure>"""


def links() -> str:
    a, rest = answer_and_rest("Links and search")
    return band("Links and search", 8, f'<div class="split rev"><div>{a}{rest}</div>{links_scene()}</div>')


def stickers() -> str:
    a, rest = answer_and_rest("Stickers and merit badges")
    st = "".join(
        f'<li style="--i:{k};--r:{((k * 37) % 17) - 8}deg">{art.sticker(s["svg"], f"st{k}", s["label"])}<span>{html.escape(s["label"])}</span></li>'
        for k, s in enumerate(S.stickers())
    )
    bd = "".join(
        f'<li id="badge-{b["id"]}" style="--i:{k}">{art.patch(b["patch"], f"bd{k}", b["name"])}<h3>{html.escape(b["name"])}</h3><p>{html.escape(b["how"])}</p></li>'
        for k, b in enumerate(S.badges())
    )
    body = (
        f"{a}{rest}"
        f'<h3 class="sub">The sticker sheet</h3><ul class="sheetgrid scene" data-scene>{st}</ul>'
        f'<h3 class="sub">The sash: {len(S.badges())} merit badges</h3><ul class="sash scene" data-scene>{bd}</ul>'
    )
    return band("Stickers and merit badges", 9, body)


def vault() -> str:
    a, rest = answer_and_rest("A vault that sets itself up")
    tree = next(code for lang, code in S.fences(S.section("Your files")) if "shelf.yml" in code)
    lines = tree.split("\n")
    rows = []
    for k, ln in enumerate(lines):
        path, *note = re.split(r"\s{2,}", ln.strip())
        ind = (len(ln) - len(ln.lstrip())) // 2
        rows.append(
            f'<li style="--i:{k}"><span class="p" style="--ind:{ind}">{html.escape(path)}</span>'
            f'<span class="d">{html.escape(" ".join(note))}</span></li>'
        )
    rows = "".join(rows)
    files = S.section("Your files")
    rest_files = files[files.index("```", files.index("```") + 3) + 3 :]
    sheet = """<div class="backup" aria-label="The Backup sheet"><h3>Backup</h3>
<p class="hint">Your notes are Markdown files in the vault folder, on this Mac. Nothing leaves it unless you put the folder somewhere that syncs.</p>
<p class="lbl">iCloud</p>
<p class="check"><span class="box" aria-hidden="true"></span>Keep a backup copy of notes in iCloud Drive/Cairn Backup</p>
<p class="hint">One way: Cairn copies changes there a few seconds after you save. Notes you delete move to the backup's .trash folder.</p>
<p class="acts"><span class="b">Back up now</span><span class="b on">Done</span></p></div>"""
    body = (
        f'{a}<div class="split even"><div>{rest}<div class="backupwrap scene" data-scene>{sheet}</div>'
        f'<p class="aside">The Backup sheet, in Cairn\'s own words.</p></div>'
        f'<div><figure class="term files scene" data-scene><div class="bar" aria-hidden="true"><i></i><i></i><i></i><span>your vault: any folder</span></div><ol>{rows}</ol></figure>'
        f'<h3 class="sub small" id="files">{html.escape(QUESTIONS["Your files"][1])}</h3>{blocks(rest_files)}</div></div>'
    )
    return band("A vault that sets itself up", 10, body, alt=True)


def claude() -> str:
    sec = clean(S.section("Claude can read it"))
    first = sec.split("\n\n")[0]
    code = S.fences(sec)[0][1]
    rows = S.readme_tools()
    tbl = "".join(
        f'<tr id="{names[0].replace("_", "-")}"><th scope="row">{" / ".join(f"<code>{n}</code>" for n in names)}</th><td>{inline(d)}</td></tr>'
        for names, d in rows
    )
    after = sec[sec.rindex("|") + 1 :].strip()
    term = """<figure class="term mcp scene" data-scene aria-label="A Claude session: asked what I wrote about the ridge loop, Claude calls cairn_search and finds Ridge loop in Trail Log; asked to add today's trail conditions, it calls cairn_append and adds two lines.">
<div class="bar" aria-hidden="true"><i></i><i></i><i></i><span>claude · cairn-mcp</span></div>
<ol>
<li style="--i:0"><span class="p">&gt;</span> What did I write about the ridge loop?</li>
<li style="--i:1"><span class="ok">●</span> cairn_search(<span class="s">"ridge loop"</span>)</li>
<li style="--i:2"><span class="d">  └ Ridge loop · Trail Log · Nov 16</span></li>
<li style="--i:3">Switchbacks before sunrise, a taller cairn at the top, frost on the boardwalk.</li>
<li style="--i:4"><span class="p">&gt;</span> Add today's trail conditions to it.</li>
<li style="--i:5"><span class="ok">●</span> cairn_append(<span class="s">"Ridge loop"</span>, …)</li>
<li style="--i:6"><span class="d">  └ Added 2 lines</span></li>
<li style="--i:7" class="new"><span class="d">Ridge loop, in Cairn:</span> Nov 17: dry and fast, ice gone from the bridge.</li>
</ol>
<figcaption>The session from the README's own picture: cairn-mcp's tools, called by Claude.</figcaption>
</figure>"""
    body = (
        f'<div class="split"><div><p class="answer">{inline(first)}</p>'
        f'<pre><code class="language-sh">{html.escape(code)}</code></pre><p>{inline(after)}</p></div>{term}</div>'
        f'<table class="tbl stack tools"><caption>The tools cairn-mcp gives Claude</caption><thead><tr><th scope="col">Tool</th><th scope="col">What it does</th></tr></thead><tbody>{tbl}</tbody></table>'
    )
    return band("Claude can read it", 11, body)


def keys() -> str:
    rows = S.table(S.section("Keys"))
    return band("Keys", 12, f'<p class="answer">Every shortcut from the README, in one place.</p>{md_table(rows, cls="tbl stack keys")}', alt=True)


def develop() -> str:
    sec = clean(S.section("Develop"))
    first = sec.split("\n\n")[0]
    rest = sec[len(first) :]
    return band("Develop", 13, f'<p class="answer">{inline(first)}</p>{blocks(rest)}')


def release_band() -> str:
    a, _ = answer_and_rest("Releases")
    rels = S.releases()[:6]
    lis = "".join(
        f'<li style="--i:{k}"><a href="releases/#v{r["version"].replace(".", "-")}"><b>{r["version"]}</b><span>{html.escape(r["title"])}</span>'
        + (f'<time datetime="{r["date"]}">{r["date"]}</time>' if r["date"] else "")
        + "</a></li>"
        for k, r in enumerate(rels)
    )
    body = f'{a}<ol class="timeline scene" data-scene="quiet">{lis}</ol><p><a class="btn" href="releases/">Every release, from {S.releases()[-1]["version"]}</a></p>'
    return band("Releases", 14, body, alt=True)


def faq() -> str:
    lic_q = QUESTIONS["License"][1]
    S.need(any(q == lic_q for q, _ in FAQ), "the FAQ must answer the README's License section")
    qs = "".join(
        f'<div id="{"license" if q == lic_q else f"faq-{k + 1}"}"><h3>{html.escape(q)}</h3><p class="a">{inline(a)}</p></div>'
        for k, (q, a) in enumerate(FAQ)
    )
    return f"""<section class="band" id="faq" aria-labelledby="faq-h"><div class="wrap">
<span class="run"><b>015</b> / FAQ</span>
<h2 id="faq-h">Questions people ask about Cairn</h2>
<p class="intro">Each answer is a sentence from Cairn's README, word for word.</p>
<div class="faq">{qs}</div>
</div></section>"""


# --- Structured data -------------------------------------------------------------------------------


def howtos() -> list[dict]:
    steps = S.install_steps()
    mcp = S.fences(S.section("Claude can read it"))[0][1].split("\n")
    dev = S.fences(S.section("Develop"))[0][1].split("\n")
    req = re.search(r"Requires (.+?)\.", S.section("Develop")).group(1)
    tools = [t.strip() for t in re.split(r",| and ", req) if t.strip()]
    return [
        {
            "@type": "HowTo", "@id": SITE + "#howto-install", "name": "Install Cairn on a Mac",
            "description": plain(clean(S.section("Install")).split("\n\n")[0]),
            "step": [
                {"@type": "HowToStep", "position": k + 1, "name": t, "text": plain(f"{t} {rest}" if rest[:1].islower() else f"{t}. {rest}"), "url": SITE + f"#step-{k + 1}"}
                for k, (t, rest) in enumerate(steps)
            ],
        },
        {
            "@type": "HowTo", "@id": SITE + "#howto-claude", "name": "Let Claude read your Cairn notes",
            "description": plain(clean(S.section("Claude can read it")).split("\n\n")[0]),
            "tool": [{"@type": "HowToTool", "name": "Rust (cargo)"}, {"@type": "HowToTool", "name": "Claude Code"}],
            "step": [
                {"@type": "HowToStep", "position": 1, "name": "Build cairn-mcp", "text": mcp[0], "url": SITE + "#claude"},
                {"@type": "HowToStep", "position": 2, "name": "Add it to Claude", "text": mcp[1], "url": SITE + "#claude"},
            ],
        },
        {
            "@type": "HowTo", "@id": SITE + "#howto-build", "name": "Build Cairn from source",
            "tool": [{"@type": "HowToTool", "name": t} for t in tools],
            "step": [
                {"@type": "HowToStep", "position": k + 1, "name": c.split("#")[0].strip(), "text": f"Run {c.split('#')[0].strip()}" + (f": {plain(c.split('#', 1)[1].strip())}." if "#" in c else "."), "url": SITE + "#develop"}
                for k, c in enumerate(x for x in dev if x.strip())
            ],
        },
    ]  # fmt: skip


def site_nodes(url: str, name: str, desc: str, crumbs: list[tuple[str, str]]) -> list[dict]:
    ver = S.version()
    when = S.last_commit_date()
    return [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "inLanguage": "en", "publisher": {"@id": ORG_ID}},
        ORG,
        {
            "@type": "WebPage", "@id": url + "#webpage", "url": url, "name": name, "description": desc,
            "isPartOf": {"@id": SITE + "#website"}, "about": {"@id": SITE + "#app"}, "inLanguage": "en",
            "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + "og.png", "width": 1200, "height": 630},
            "breadcrumb": {
                "@type": "BreadcrumbList",
                "itemListElement": [{"@type": "ListItem", "position": k + 1, "name": n, "item": u} for k, (n, u) in enumerate(crumbs)],
            },
            "speakable": {"@type": "SpeakableSpecification", "cssSelector": [".hero .lede", ".answer", ".faq .a"]},
            "mentions": [
                {"@type": "Thing", "name": "Markdown", "sameAs": "https://en.wikipedia.org/wiki/Markdown"},
                {"@type": "Thing", "name": "Cairn", "description": "A stack of stones that marks a trail.", "sameAs": "https://en.wikipedia.org/wiki/Cairn"},
                {"@type": "Thing", "name": "Model Context Protocol", "url": "https://modelcontextprotocol.io"},
                {"@type": "SoftwareApplication", "name": "Claude Code", "url": "https://claude.com/claude-code"},
                {"@type": "Thing", "name": "SQLite FTS5", "url": "https://sqlite.org/fts5.html"},
            ],
            "dateModified": when, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
        {
            "@type": "SoftwareApplication", "@id": SITE + "#app", "name": NAME, "alternateName": "Cairn notebook",
            "description": plain(S.intro()["summary"]), "applicationCategory": "ProductivityApplication",
            "operatingSystem": "macOS", "softwareVersion": ver, "downloadUrl": LATEST, "installUrl": SITE + "#install",
            "releaseNotes": SITE + "releases/", "softwareRequirements": "A Mac with Apple silicon or an Intel processor",
            "processorRequirements": "arm64 (Apple silicon) or x86-64 (Intel)",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "license": "https://opensource.org/licenses/MIT", "isAccessibleForFree": True,
            "featureList": [plain(k) for k in QUESTIONS if k not in ("Install", "Keys", "Develop", "Releases", "License", "Your files")],
            "image": SITE + "og.png", "screenshot": SITE + "og.png", "url": SITE, "sameAs": [REPO],
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
        {
            "@type": "SoftwareSourceCode", "@id": SITE + "#source", "name": NAME, "codeRepository": REPO,
            "programmingLanguage": ["Rust", "TypeScript"], "runtimePlatform": "Tauri 2 on macOS",
            "license": "https://opensource.org/licenses/MIT", "targetProduct": {"@id": SITE + "#app"},
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
    ]  # fmt: skip


def landing_graph() -> list[dict]:
    nodes = site_nodes(SITE, TITLE, DESC, [("Cairn", SITE)])
    nodes.append(
        {
            "@type": "FAQPage", "@id": SITE + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}, "url": SITE + ("#license" if q == QUESTIONS["License"][1] else f"#faq-{k + 1}")}
                for k, (q, a) in enumerate(FAQ)
            ],
        }
    )  # fmt: skip
    nodes += howtos()
    nodes.append(
        {
            "@type": "ItemList", "@id": SITE + "#badges", "name": "Cairn's merit badges",
            "numberOfItems": len(S.badges()),
            "itemListElement": [
                {"@type": "ListItem", "position": k + 1, "name": b["name"], "description": b["how"], "url": SITE + f"#badge-{b['id']}"}
                for k, b in enumerate(S.badges())
            ],
        }
    )  # fmt: skip
    return nodes


DESC = "Cairn is a markdown notebook app for the Mac, made like a pocket memo book: plain files in a folder you choose, kraft covers and an iA Writer-style editor."


def landing() -> str:
    page = (
        head(title=TITLE, desc=DESC, url=SITE, depth=0, graph=landing_graph())
        + header(0)
        + '<main id="main">'
        + hero() + what() + install() + editor() + paper() + shelf() + covers() + notebook_mode()
        + links() + stickers() + vault() + claude() + keys() + develop() + release_band() + faq()
        + "</main>" + footer(0)
    )  # fmt: skip
    return page


# --- Releases page ---------------------------------------------------------------------------------

REL_URL = SITE + "releases/"
REL_TITLE = "Cairn releases: every version and what changed"


def releases_page() -> str:
    rels = S.releases()
    desc = f"Every Cairn release from {rels[-1]['version']} to {rels[0]['version']}: what changed in each version of the markdown notebook app for the Mac, from CHANGELOG.md."
    arts = []
    for k, r in enumerate(rels):
        rid = "v" + r["version"].replace(".", "-")
        when = f'<time datetime="{r["date"]}">{r["date"]}</time>' if r["date"] else ""
        latest = '<span class="k now">latest</span>' if k == 0 else ""
        arts.append(
            f'<article class="rel" id="{rid}" aria-labelledby="{rid}-h"><header><h2 id="{rid}-h"><span class="v">{r["version"]}</span> {html.escape(r["title"])}</h2>'
            f'<p class="meta">{latest}{when}<a href="{REPO}/releases/tag/v{r["version"]}">Tag v{r["version"]}</a></p></header>'
            f"<div>{blocks(r['body'], 1)}</div></article>"
        )
    intro = S.changelog().split("\n## ")[0].replace("# Changelog", "").strip()
    graph = site_nodes(REL_URL, REL_TITLE, desc, [("Cairn", SITE), ("Releases", REL_URL)])
    graph[2]["@type"] = ["WebPage", "CollectionPage"]
    graph[2]["mainEntity"] = {
        "@type": "ItemList", "numberOfItems": len(rels),
        "itemListElement": [
            {"@type": "ListItem", "position": k + 1, "name": f"Cairn {r['version']}: {r['title']}", "url": REL_URL + "#v" + r["version"].replace(".", "-")}
            for k, r in enumerate(rels)
        ],
    }  # fmt: skip
    return (
        head(title=REL_TITLE, desc=desc, url=REL_URL, depth=1, graph=graph)
        + header(1)
        + f"""<main id="main"><section class="hero slim" aria-labelledby="rel-h"><div class="wrap">
<span class="run"><b>000</b> / Releases</span>
<h1 id="rel-h">What changed in each version of Cairn?</h1>
<p class="lede answer">{inline(intro, 1)} The newest is {rels[0]["version"]}, <em>{html.escape(rels[0]["title"])}</em>.</p>
<ul class="cta"><li><a class="btn on" href="{LATEST}">{art.DOWN}Download {rels[0]["version"]}</a></li><li><a class="btn" href="../feed.xml">Follow the feed</a></li></ul>
</div></section>
<section class="band" aria-label="Every release"><div class="wrap"><div class="rels">{"".join(arts)}</div></div></section></main>"""
        + footer(1, REL_URL, REL_TITLE)
    )


def page_404() -> str:
    # Absolute links: a 404 can be served at any depth.
    page = (
        head(title="Page not found · Cairn", desc="This page isn't on the Cairn site.", url=SITE + "404.html", depth=0, graph=site_nodes(SITE + "404.html", "Page not found", "This page isn't on the Cairn site.", [("Cairn", SITE)]), robots="noindex")
        + header(0)
        + f"""<main id="main"><section class="hero slim"><div class="wrap"><span class="run"><b>404</b> / Off the trail</span>
<h1>No cairn marks this spot.</h1><p class="lede">The page you asked for isn't here. The trail starts back at the home page.</p>
<ul class="cta"><li><a class="btn on" href="{SITE}">Back to Cairn</a></li><li><a class="btn" href="{SITE}releases/">Releases</a></li></ul></div></section></main>"""
        + footer(0)
    )  # fmt: skip
    page = re.sub(r'(href|src)="(?!https?:|#)(?:\./)?([^"]*)"', lambda m: f'{m.group(1)}="{SITE}{m.group(2)}"', page)
    page = re.sub(r'(href|src)="#(?!main)([^"]+)"', lambda m: f'{m.group(1)}="{SITE}#{m.group(2)}"', page)
    return page.replace("url(fonts/", f"url({SITE}fonts/")


# --- Machine-readable files ------------------------------------------------------------------------


def llms_txt() -> str:
    i = S.intro()
    lines = [
        f"# {NAME}", "", f"> {plain(i['tagline'])} {plain(i['summary'])}", "",
        plain(i["pronounce"]), "", plain(i["about"]), "",
        f"Made by ry-ops ({BRAND_URL}). Version {S.version()}. MIT license. macOS (Apple silicon and Intel).", "",
        "## Pages", "",
        f"- [{NAME}]({SITE}): what Cairn is, install, editor, paper, shelf, covers, notebook mode, links and search, stickers and badges, the vault, Claude (MCP), keys, develop, FAQ",
        f"- [Releases]({REL_URL}): every version from CHANGELOG.md",
        f"- [Everything in one file]({SITE}llms-full.txt)",
        f"- [Cairn as JSON]({SITE}cairn.json)",
        f"- [Release feed]({SITE}feed.xml)", "",
        "## Links", "",
        f"- [Download (latest release)]({LATEST})",
        f"- [Source]({REPO})",
        f"- [README]({BLOB}README.md)",
        f"- [ry-ops]({BRAND_URL})", "",
    ]  # fmt: skip
    return "\n".join(lines)


def llms_full() -> str:
    _, secs = S.sections(S.readme())
    out = [llms_txt(), "", "## README", ""]
    for k, body in secs.items():
        aid, q = QUESTIONS[k]
        clean = re.sub(r"^<img[^\n]*\n?", "", body, flags=re.M).strip()
        out += [f"### {q}", "", f"(README section: {k}, {SITE}#{aid})", "", clean, ""]
    out += ["## FAQ", ""] + [f"Q: {q}\nA: {plain(a)}\n" for q, a in FAQ]
    out += ["## Releases", ""] + [f"### {r['version']} — {r['title']}" + (f" ({r['date']})" if r["date"] else "") + f"\n\n{r['body']}\n" for r in S.releases()]
    return "\n".join(out)


def cairn_json() -> str:
    data = {
        "name": NAME, "version": S.version(), "url": SITE, "source": REPO, "download": LATEST,
        "summary": plain(S.intro()["summary"]), "by": {"name": BRAND, "url": BRAND_URL},
        "papers": S.papers(),
        "editions": S.editions(),
        "cover_styles": [
            {"id": p["id"], "label": p["label"], "style": p["style"], "colorways": [{"id": c["id"], "label": c["label"], "plate": c["plate"], **({"ruling": c["ruling"]} if c.get("ruling") else {})} for c in p["colorways"]]}
            for p in S.presets()
        ],
        "stickers": [{"id": s["id"], "label": s["label"]} for s in S.stickers()],
        "badges": [{"id": b["id"], "name": b["name"], "how": b["how"]} for b in S.badges()],
        "mcp_tools": [{"names": n, "does": plain(d)} for n, d in S.readme_tools()],
        "keys": [{"key": plain(r[0].replace("\\|", "|")), "action": plain(r[1])} for r in S.table(S.section("Keys"))[1:]],
        "releases": [{"version": r["version"], "title": r["title"], "date": r["date"]} for r in S.releases()],
    }  # fmt: skip
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def feed_xml() -> str:
    rels = S.releases()
    updated = (rels[0]["date"] or S.last_commit_date()) + "T00:00:00Z"
    entries = []
    for r in rels:
        rid = "v" + r["version"].replace(".", "-")
        when = (r["date"] or S.last_commit_date()) + "T00:00:00Z"
        entries.append(
            f"<entry><title>Cairn {r['version']}: {html.escape(r['title'])}</title>"
            f'<link href="{REL_URL}#{rid}"/><id>{REL_URL}#{rid}</id><updated>{when}</updated>'
            f'<content type="html">{html.escape(blocks(r["body"], 1))}</content></entry>'
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
        f"<title>Cairn releases</title><subtitle>{html.escape(plain(S.intro()['summary']))}</subtitle>"
        f'<link href="{SITE}feed.xml" rel="self"/><link href="{REL_URL}"/><id>{SITE}feed.xml</id>'
        f"<updated>{updated}</updated><author><name>{BRAND}</name><uri>{BRAND_URL}</uri></author>"
        f"<icon>{SITE}favicon.svg</icon><logo>{SITE}ry-ops.png</logo>" + "".join(entries) + "</feed>\n"
    )


def manifest() -> str:
    return json.dumps(
        {
            "name": "Cairn", "short_name": "Cairn", "description": plain(S.intro()["summary"]),
            "start_url": "./", "scope": "./", "display": "browser", "background_color": "#f2f0e9", "theme_color": "#f2f0e9",
            "icons": [{"src": "ry-ops.png", "sizes": "512x512", "type": "image/png"}, {"src": "favicon.svg", "sizes": "any", "type": "image/svg+xml"}],
        },
        indent=2,
    ) + "\n"  # fmt: skip


def sitemap() -> str:
    when = S.last_commit_date()
    urls = "".join(f"<url><loc>{u}</loc><lastmod>{when}</lastmod></url>" for u in (SITE, REL_URL))
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'


def favicon() -> str:
    """The ry-ops mark, dark on light and light on dark."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{art.RYOPS_BOX}"><style>path{{fill:#161514}}'
        f"@media (prefers-color-scheme:dark){{path{{fill:#f2f0e9}}}}</style><path d=\"{art.RYOPS_PATH}\"/></svg>\n"
    )


# --- Social card -----------------------------------------------------------------------------------


def draw_og() -> None:
    """Redraw site/og.png from the social card SVG, with rsvg-convert or librsvg via ctypes."""
    k = S.edition("kraft")
    svg = art.social_card(og_facts(), S.version(), (k["stock"], k["ink"])).encode()
    out = HERE / "og.png"
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-w", "1200", "-h", "630", "-o", str(out)], input=svg, check=True)
    else:
        import ctypes

        lib, cairo = ctypes.CDLL("librsvg-2.so.2"), ctypes.CDLL("libcairo.so.2")

        class Rect(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double), ("w", ctypes.c_double), ("h", ctypes.c_double)]

        lib.rsvg_handle_new_from_data.restype = ctypes.c_void_p
        lib.rsvg_handle_new_from_data.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
        lib.rsvg_handle_render_document.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(Rect), ctypes.c_void_p]
        cairo.cairo_image_surface_create.restype = ctypes.c_void_p
        cairo.cairo_create.restype = ctypes.c_void_p
        cairo.cairo_create.argtypes = [ctypes.c_void_p]
        cairo.cairo_surface_write_to_png.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        h = lib.rsvg_handle_new_from_data(svg, len(svg), None)
        assert h, "librsvg couldn't read the social card"
        surf = cairo.cairo_image_surface_create(0, 1200, 630)
        assert lib.rsvg_handle_render_document(h, cairo.cairo_create(surf), ctypes.byref(Rect(0, 0, 1200, 630)), None)
        assert cairo.cairo_surface_write_to_png(surf, str(out).encode()) == 0
    (HERE / "og.json").write_text(json.dumps(og_stamp()) + "\n")


# --- Build -----------------------------------------------------------------------------------------


def build(out: Path) -> None:
    _, secs = S.sections(S.readme())
    unknown = [k for k in secs if k not in QUESTIONS]
    S.need(not unknown, f"README has sections the site doesn't show yet: {unknown} (add them to QUESTIONS in site/build.py)")
    if out.exists():
        shutil.rmtree(out)
    (out / "releases").mkdir(parents=True)
    files = {
        "index.html": landing(),
        "releases/index.html": releases_page(),
        "404.html": page_404(),
        "llms.txt": llms_txt(),
        "llms-full.txt": llms_full(),
        "cairn.json": cairn_json(),
        "feed.xml": feed_xml(),
        "site.webmanifest": manifest(),
        "sitemap.xml": sitemap(),
        "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n",
        "favicon.svg": favicon(),
        ".nojekyll": "",
    }
    for name, text in files.items():
        (out / name).write_text(text)
    for name in ("site.js", "og.png", "ry-ops.png"):
        shutil.copy(HERE / name, out / name)
    shutil.copytree(HERE / "fonts", out / "fonts")


if __name__ == "__main__":
    if sys.argv[1:] == ["--og"]:
        draw_og()
        print("drew", HERE / "og.png")
    else:
        dest = Path(sys.argv[1]) if sys.argv[1:] else ROOT / "_site"
        build(dest)
        print("built", dest)
