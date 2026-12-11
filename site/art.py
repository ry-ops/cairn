"""Inline SVG art for the Cairn site.

Two kinds of art live here. Cairn's own pictures (the cover presets, the stickers, the merit
badge patches and the kraft cover's stacking cairn) are read from the app's source and inlined
as they are, so the site shows exactly what the app draws. The scenes around them (the trail in
the hero, the shelf, notebook mode, the social card) are drawn for the site in the page's CSS
variables, so they follow light and dark mode.

Motion rule, borrowed from Cairn's covers: every scene moves once, when it scrolls into view, and
then holds still. Each picture's default attributes are its final frame, so a reader with
reduced motion, with "Pause motion" on, without JavaScript, or looking at a still render, sees
the whole outcome. SMIL animations get begin="indefinite" and site.js starts them; CSS motion
only runs on a scene that site.js has marked to play.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent

# --- ry-ops mark and small icons (shared with every ry-ops site) -----------------------------

RYOPS_PATH = re.search(r' d="([^"]+)"', (HERE / "ry-ops.svg").read_text()).group(1)
RYOPS_BOX = "0 0 163.493 180.469"


def ryops(cls: str = "mark", title: str = "") -> str:
    """The ry-ops mark in the current text colour, so it follows light and dark mode."""
    label = f'role="img" aria-label="{escape(title)}"' if title else 'aria-hidden="true"'
    return f'<svg class="{cls}" viewBox="{RYOPS_BOX}" {label} focusable="false"><path fill="currentColor" d="{RYOPS_PATH}"/></svg>'


SUN = (
    '<svg class="sun ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/>'
    '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
)
MOON = '<svg class="moon ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'
STAR = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/></svg>'
)
DOWN = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/></svg>'
)


def svg(w: float, h: float, cls: str, tid: str, title: str, desc: str, body: str) -> str:
    return (
        f'<svg class="art {cls}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{tid}-t {tid}-d" '
        f'xmlns="http://www.w3.org/2000/svg"><title id="{tid}-t">{escape(title)}</title>'
        f'<desc id="{tid}-d">{escape(desc)}</desc>{body}</svg>'
    )


# --- Inlining Cairn's own SVGs -----------------------------------------------------------------

ANIM_TAG = re.compile(r"<(animate|animateTransform|animateMotion|set)\b")


def prefix_ids(markup: str, p: str) -> str:
    """Give every id in `markup` the prefix `p-`, and every reference to it, so that many copies
    of the same SVG can live in one page without clipping or filtering each other."""
    ids = set(re.findall(r'\bid="([^"]+)"', markup))
    for i in sorted(ids, key=len, reverse=True):
        markup = markup.replace(f'id="{i}"', f'id="{p}-{i}"')
        markup = markup.replace(f"url(#{i})", f"url(#{p}-{i})")
        markup = markup.replace(f'href="#{i}"', f'href="#{p}-{i}"')
    return markup


def one_shot(markup: str) -> str:
    """Hold every SMIL animation until site.js starts it. The attributes underneath are the final
    frame, which is what shows until then (and for good with reduced motion or Pause motion)."""
    tags = ANIM_TAG.findall(markup)
    if re.search(r"<(?:animate|animateTransform|animateMotion|set)\b[^>]*\bbegin=", markup):
        raise SystemExit("a Cairn SVG sets its own animation begin; site/art.py expects it to start at load")
    out = ANIM_TAG.sub(lambda m: f'<{m.group(1)} begin="indefinite"', markup)
    assert len(ANIM_TAG.findall(out)) == len(tags)
    return out


def inner(svg_text: str) -> str:
    """The children of an SVG file's root element, without comments."""
    body = re.sub(r"<!--.*?-->", "", svg_text, flags=re.S)
    body = body[body.index(">", body.index("<svg")) + 1 : body.rindex("</svg>")]
    return re.sub(r">\s+<", "><", body.strip())


def recolor(markup: str, swap: dict[str, str]) -> str:
    """Cairn's colorway rule (src/cover-presets/index.ts): one case-insensitive pass that swaps
    each default hex for its replacement."""
    if not swap:
        return markup
    rx = re.compile("|".join(re.escape(k) for k in swap), re.I)
    return rx.sub(lambda m: swap.get(m.group(0).lower(), m.group(0)), markup)


# --- The kraft cover, ported from src/components/Cover.tsx ------------------------------------

# The kraft cover's cairn, stone by stone: (cx, cy, rx, ry), bottom first. Same numbers as the app.
STONES = [(20, 56, 22, 7), (18.5, 42, 16.5, 6.2), (21.5, 30, 11.8, 5.3), (20, 19.5, 7.6, 4.4), (20.8, 11, 4.1, 3.1)]


def stacking_cairn() -> str:
    """Cairn's stacking cairn: each stone drops on with a small bounce, bottom to top, then the top
    one nearly topples, rocks back and settles. A port of stackingCairnSvg() in Cover.tsx, in the
    mark's own units, filled with the cover's ink."""
    k = lambda n: f"{n:.3f}"  # noqa: E731
    ease = "0.3 0 0.7 1"
    out = []
    for i, (cx, cy, rx, ry) in enumerate(STONES):
        a = 0.04 + i * 0.11
        land = a + 0.1
        drop = (
            '<animateTransform attributeName="transform" type="translate" values="0 -28;0 -28;0 0;0 -3;0 0;0 0" '
            f'keyTimes="0;{k(a)};{k(land)};{k(land + 0.03)};{k(land + 0.06)};1" calcMode="spline" '
            'keySplines="0 0 1 1;0.5 0 1 1;0 0 0.4 1;0.6 0 1 1;0 0 1 1" dur="2.6s" fill="freeze"/>'
            f'<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{k(a)};{k(a + 0.02)};1" dur="2.6s" fill="freeze"/>'
        )
        el = f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}">{drop}</ellipse>'
        if i < len(STONES) - 1:
            out.append(el)
            continue
        px, py = cx, cy + ry
        vals = ";".join(f"{d} {px} {py}" for d in (0, 0, -32, 14, -6, 2, 0))
        out.append(
            f'<g><animateTransform attributeName="transform" type="rotate" values="{vals}" '
            'keyTimes="0;0.66;0.76;0.85;0.92;0.97;1" calcMode="spline" '
            f'keySplines="0 0 1 1;{ease};{ease};{ease};{ease};{ease}" dur="2.6s" fill="freeze"/>{el}</g>'
        )
    return one_shot("".join(out))


def still_cairn() -> str:
    return "".join(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>' for cx, cy, rx, ry in STONES)


def cover(pid: str, *, no: int, title: str, art: str = "", moving: bool = True) -> str:
    """A pocket-notebook cover in Cairn's 140 x 220 box: kraft stock (or printed art), two staples
    on the spine, the edition number and the title plate. Stock and ink come from the CSS
    variables --stock and --ink2c on the element around it, so an edition chip can change them."""
    if art:
        face = (
            f'<svg x="0" y="0" width="140" height="220" viewBox="0 0 350 550" preserveAspectRatio="xMidYMid slice">{art}</svg>'
        )
    else:
        cairn = stacking_cairn() if moving else still_cairn()
        face = (
            '<rect class="cv-stock" width="140" height="220" filter="url(#grain)"/>'
            f'<g class="cv-ink" transform="translate(50 64)">{cairn}</g>'
        )
    plate = '<rect class="cv-stock" x="13" y="16" width="68" height="14" rx="2" opacity=".9"/>' if art else ""
    label = 'class="cv-stock cv-line" fill-opacity=".92"' if art else 'class="cv-line" fill="none"'
    return (
        f'<defs><clipPath id="{pid}-c"><rect width="140" height="220" rx="5"/></clipPath></defs>'
        f'<g clip-path="url(#{pid}-c)">{face}'
        '<rect width="7" height="220" fill="#000" opacity=".1"/>'
        '<rect x="2.2" y="52" width="2.2" height="18" rx="1" fill="#b9bcc0"/>'
        '<rect x="2.2" y="150" width="2.2" height="18" rx="1" fill="#b9bcc0"/></g>'
        f'{plate}<text class="cv-ink cv-no" x="18" y="26">No. {no:04d}</text>'
        f'<rect {label} x="16" y="150" width="108" height="46" stroke-width="1.2"/>'
        f'<text class="cv-ink cv-title" x="70" y="{178 if len(title) < 17 else 177}" text-anchor="middle">{escape(title)}</text>'
    )


def cover_svg(pid: str, *, no: int, title: str, art: str = "", label: str = "", moving: bool = True) -> str:
    aria = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true"'
    return f'<svg class="cv" viewBox="0 0 140 220" {aria}>{cover(pid, no=no, title=title, art=art, moving=moving)}</svg>'


# Shared filters, drawn once per page: kraft grain (Cover.tsx's #grain) and the die-cut vinyl edge
# (Cover.tsx's #diecut) that gives a sticker its white margin and its shadow.
DEFS = (
    '<svg class="defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
    '<filter id="grain" x="0" y="0" width="100%" height="100%">'
    '<feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="7" result="n"/>'
    '<feColorMatrix in="n" type="saturate" values="0" result="g"/>'
    '<feComponentTransfer in="g" result="a"><feFuncA type="table" tableValues="0 0.22"/></feComponentTransfer>'
    '<feComposite in="a" in2="SourceGraphic" operator="in" result="speck"/>'
    '<feBlend in="SourceGraphic" in2="speck" mode="multiply"/></filter>'
    '<filter id="diecut" x="-20%" y="-20%" width="140%" height="140%">'
    '<feMorphology in="SourceAlpha" operator="dilate" radius="3" result="edge"/>'
    '<feFlood flood-color="#fbf8f1"/><feComposite in2="edge" operator="in" result="margin"/>'
    '<feGaussianBlur in="edge" stdDeviation="1.6" result="blur"/><feOffset in="blur" dx="0.8" dy="1.6" result="drop"/>'
    '<feFlood flood-color="#000" flood-opacity="0.32"/><feComposite in2="drop" operator="in" result="shadow"/>'
    '<feMerge><feMergeNode in="shadow"/><feMergeNode in="margin"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
    "</defs></svg>"
)


# --- Stickers and badges -------------------------------------------------------------------------

def sticker(raw: str, pid: str, label: str) -> str:
    """One of Cairn's die-cut stickers, unchanged, with the app's die-cut edge."""
    body = prefix_ids(inner(raw), pid)
    return (
        f'<svg class="stk" viewBox="0 0 120 120" role="img" aria-label="{escape(label)} sticker">'
        f'<g filter="url(#diecut)">{body}</g></svg>'
    )


def patch(spec: dict, pid: str, label: str) -> str:
    """An embroidered merit badge: a port of patchSvg() in src/badges.ts (twill ground,
    satin-stitched border, running stitch inside the edge, icon in thread)."""
    shape = spec["shape"]
    outline = {
        "circle": '<circle cx="60" cy="60" r="52"/>',
        "shield": '<path d="M60 8 L104 22 V58 C104 86 84 104 60 112 C36 104 16 86 16 58 V22 Z"/>',
        "hex": '<path d="M60 6 L107 33 V87 L60 114 L13 87 V33 Z"/>',
    }[shape]
    inner_line = {
        "circle": '<circle cx="60" cy="60" r="44"/>',
        "shield": '<path d="M60 17 L96 28 V58 C96 81 80 96 60 103 C40 96 24 81 24 58 V28 Z"/>',
        "hex": '<path d="M60 15 L99 38 V82 L60 105 L21 82 V38 Z"/>',
    }[shape]
    body = (
        '<defs><filter id="twill" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="1.4 0.18" numOctaves="2" seed="5"/>'
        '<feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -0.9 0.55"/></filter>'
        f'<clipPath id="in">{outline}</clipPath></defs>'
        f'<g fill="{spec["ground"]}">{outline}</g>'
        '<g clip-path="url(#in)"><rect width="120" height="120" filter="url(#twill)" transform="rotate(-35 60 60)" opacity="0.5"/></g>'
        f'<g class="satin" fill="none" stroke="{spec["border"]}" stroke-width="9" pathLength="100">{outline}</g>'
        f'<g fill="none" stroke="#fff" stroke-opacity="0.22" stroke-width="9" stroke-dasharray="1.2 1.6">{outline}</g>'
        f'<g fill="none" stroke="{spec["border"]}" stroke-width="1.6" stroke-dasharray="3 2.4">{inner_line}</g>'
        f'<g class="thread" fill="{spec["thread"]}" stroke="none">{spec["icon"]}</g>'
    )
    return f'<svg class="patch" viewBox="0 0 120 120" role="img" aria-label="{escape(label)} merit badge">{prefix_ids(body, pid)}</svg>'


# --- Hero: a trail of cairns, and the notebook they go in --------------------------------------

HERO_TITLE = "Notes as markers you leave behind"
HERO_DESC = (
    "A trail climbs a ridge. At each turn a small cairn of stones appears with a note's name "
    "beside it: Welcome, Strike log, Ridge loop, First frost. On the desk beside the trail, "
    "notebook No. 0001, First Cairn, lies on top of two others, and the cairn on its kraft "
    "cover stacks itself stone by stone; the top stone nearly topples, rocks back and settles."
)
# Note names from the sample vault that Cairn's browser preview ships with (src/store.ts).
MARKERS = ("Welcome", "Strike log", "Ridge loop", "First frost")


def _mini_cairn(x: float, y: float, s: float = 1.0) -> str:
    stones = ((0, 0, 11, 3.6), (-0.8, -7, 8.2, 3.1), (0.9, -13, 5.8, 2.6), (0, -18, 3.4, 2))
    return f'<g transform="translate({x} {y}) scale({s})">' + "".join(
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>' for cx, cy, rx, ry in stones
    ) + "</g>"


def _tag(x: float, y: float, text: str, i: int, *, anchor: str = "start") -> str:
    w = 22 + len(text) * 8.6
    tx = x if anchor == "start" else x - w
    return (
        f'<g class="tag" style="--i:{i}"><rect x="{tx}" y="{y - 20}" width="{w:.0f}" height="30" rx="4"/>'
        f'<text class="hand" x="{tx + 11}" y="{y}">{escape(text)}</text></g>'
    )


def _stack(x: float, y: float, rot: float, edition: tuple[str, str], no: int, title: str, pid: str, s: float, moving: bool) -> str:
    stock, ink = edition
    return (
        f'<g transform="translate({x} {y}) rotate({rot}) scale({s})" style="--stock:{stock};--ink2c:{ink}">'
        f'<rect class="shadow" x="4" y="8" width="140" height="220" rx="6"/>'
        f"{cover(pid, no=no, title=title, moving=moving)}</g>"
    )


def hero_wide(editions: dict[str, tuple[str, str]]) -> str:
    trail = "M70 470 C 160 452 190 400 262 392 S 380 352 402 300 S 470 228 548 214 S 640 150 700 104"
    ridge = "M0 230 L90 176 L150 196 L250 120 L330 168 L420 84 L520 150 L600 110 L700 70 L780 118"
    stops = ((262, 392), (402, 300), (548, 214), (700, 104))
    b = [
        '<rect class="desk" width="1200" height="520"/>',
        '<path class="ridge" d="' + ridge + '"/>',
        '<path class="ridge far" d="M0 260 L120 214 L210 236 L330 170 L460 214 L560 172 L700 196 L780 160"/>',
        f'<path class="trail" pathLength="100" d="{trail}"/>',
    ]
    for i, (x, y) in enumerate(stops):
        b.append(f'<g class="wp" style="--i:{i}">{_mini_cairn(x, y, 1.25)}</g>')
        b.append(_tag(x + 22, y - 14, MARKERS[i], i))
    b.append(
        '<text class="hand note" x="74" y="504">write it down now · find your way back later</text>'
    )
    b.append(_stack(898, 106, 9, editions["lake"], 17, "Canal Park", "hw2", 1.5, False))
    b.append(_stack(856, 96, -7, editions["pine"], 3, "Trail Log", "hw1", 1.5, False))
    b.append(f'<g class="lead">{_stack(820, 120, 2, editions["kraft"], 1, "First Cairn", "hw0", 1.62, True)}</g>')
    return svg(1200, 520, "hero wide", "hw", HERO_TITLE, HERO_DESC, "".join(b))


def hero_narrow(editions: dict[str, tuple[str, str]]) -> str:
    trail = "M28 520 C 90 508 110 476 160 470 S 250 440 262 404 S 312 372 362 360"
    stops = ((160, 470), (262, 404), (362, 360))
    b = [
        '<rect class="desk" width="390" height="560"/>',
        '<path class="ridge" d="M0 380 L60 340 L120 362 L190 300 L260 330 L330 276 L390 300"/>',
        f'<path class="trail" pathLength="100" d="{trail}"/>',
    ]
    for i, (x, y) in enumerate(stops):
        b.append(f'<g class="wp" style="--i:{i}">{_mini_cairn(x, y, 1.1)}</g>')
    b.append(_tag(150, 440, MARKERS[0], 0, anchor="end"))
    b.append(_tag(250, 378, MARKERS[2], 2, anchor="end"))
    b.append(_stack(180, 36, 8, editions["lake"], 17, "Canal Park", "hn2", 1.12, False))
    b.append(_stack(108, 30, -6, editions["pine"], 3, "Trail Log", "hn1", 1.12, False))
    b.append(f'<g class="lead">{_stack(118, 40, 1, editions["kraft"], 1, "First Cairn", "hn0", 1.2, True)}</g>')
    return svg(390, 560, "hero narrow", "hn", HERO_TITLE, HERO_DESC, "".join(b))


# --- The shelf -------------------------------------------------------------------------------------

SHELF_DESC = (
    "A row of six notebook covers on a kraft desk. Trail Log is picked up and dragged two places "
    "to the right while the covers it passes slide left to make room, then its menu opens with "
    "Change cover… and Move to Trash…"
)


def _spine(x: float, y: float, w: float, h: float, stock: str, ink: str, no: int, title: str, cls: str = "") -> str:
    return (
        f'<g class="bk {cls}"><rect class="shadow" x="{x + 3}" y="{y + 6}" width="{w}" height="{h}" rx="4"/>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{stock}"/>'
        f'<rect x="{x}" y="{y}" width="4" height="{h}" fill="#000" opacity=".1"/>'
        f'<text x="{x + 10}" y="{y + 18}" fill="{ink}" class="bk-no">No. {no:04d}</text>'
        f'<g fill="{ink}" transform="translate({x + w / 2 - 12} {y + h * 0.34}) scale(.6)">{still_cairn()}</g>'
        f'<rect x="{x + 8}" y="{y + h - 44}" width="{w - 16}" height="30" fill="none" stroke="{ink}" stroke-width="1"/>'
        f'<text x="{x + w / 2}" y="{y + h - 25}" fill="{ink}" text-anchor="middle" class="bk-t">{escape(title)}</text></g>'
    )


def shelf(books: list[tuple[str, str, int, str]], *, narrow: bool = False) -> str:
    """books: (stock, ink, number, title). The third book is the one that moves."""
    n = 4 if narrow else 6
    W, H = (390, 360) if narrow else (1000, 330)
    w, h, gap = (78, 124, 12) if narrow else (118, 186, 26)
    x0 = (W - (n * w + (n - 1) * gap)) / 2
    y = 70 if narrow else 60
    step = w + gap
    b = [f'<rect class="desk" width="{W}" height="{H}"/>', f'<path class="hair" d="M{x0 - 10} {y + h + 14}H{W - x0 + 10}"/>']
    mover = 2
    jump = 1 if narrow else 2
    for i, (stock, ink, no, title) in enumerate(books[:n]):
        x = x0 + i * step
        if i == mover:
            continue
        cls = "make-room" if mover < i <= mover + jump else ""
        # Books that made room sit one place to the left in the final frame.
        fx = x - step if cls else x
        b.append(f'<g class="slot {cls}" style="--dx:{step}px">{_spine(fx, y, w, h, stock, ink, no, title)}</g>')
    stock, ink, no, title = books[mover]
    fx = x0 + (mover + jump) * step
    b.append(f'<g class="slot lifted" style="--dx:{-jump * step}px">{_spine(fx, y, w, h, stock, ink, no, title)}</g>')
    mx, my = fx + w - 14, y + 26
    if narrow:
        mx = fx - 120
    b.append(
        f'<g class="menu"><rect x="{mx}" y="{my}" width="138" height="78" rx="9"/>'
        f'<text x="{mx + 14}" y="{my + 30}">Change cover…</text>'
        f'<path class="hair" d="M{mx + 10} {my + 42}H{mx + 128}"/>'
        f'<text x="{mx + 14}" y="{my + 64}" class="acc">Move to Trash…</text></g>'
    )
    b.append(f'<text class="mono dim" x="{x0}" y="{H - 22}">shelf.yml keeps the order</text>')
    return svg(W, H, "shelf " + ("narrow" if narrow else "wide"), "sn" if narrow else "sw", "Dragging a notebook along the shelf", SHELF_DESC, "".join(b))


# --- Notebook mode ---------------------------------------------------------------------------------

NB_DESC = (
    "On the Mac desktop, the North Shore notebook drops into place and its cover swings open onto "
    "a kraft inside cover, written in marker: No. 0003, North Shore, Started Nov 9, 2026, and a "
    "contents list of Split Rock, Gooseberry Falls and Ridge loop. The facing page is the "
    "Gooseberry Falls note, and its corner lifts as if a finger were about to turn it."
)
# The inside cover and the facing page say what the README's own notebook-mode picture says
# (docs/readme/notebook-mode.svg).
NB_CONTENTS = ("Split Rock", "Gooseberry Falls", "Ridge loop")


def notebook_mode(art: str, plate: tuple[str, str], *, narrow: bool = False) -> str:
    W, H = (390, 520) if narrow else (1000, 520)
    cw, ch = 210, 330
    cx = (W - cw) / 2 if narrow else W / 2
    cy = 120 if narrow else 112
    stock, ink = plate
    lx = cx - (0 if narrow else cw)
    inside = (
        f'<g class="inside"><rect x="{lx}" y="{cy}" width="{cw}" height="{ch}" rx="6" fill="#c49a6c" filter="url(#grain)"/>'
        f'<g class="hand-ink" transform="translate({lx + 22} {cy + 46})">'
        '<text class="hand" y="0">No. 0003</text>'
        '<text class="hand big" y="42">North Shore</text>'
        '<text class="hand" y="74">Started Nov 9, 2026</text>'
        '<text class="hand" y="124">Contents</text>'
        + "".join(f'<text class="hand" y="{158 + j * 32}">{j + 1}  {escape(c)}</text>' for j, c in enumerate(NB_CONTENTS))
        + "</g></g>"
    )
    dots = "nbdotsn" if narrow else "nbdots"
    page = "" if narrow else (
        f'<g class="leaf"><rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="6" class="pagef"/>'
        f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="6" fill="url(#{dots})"/>'
        f'<text class="mono dim small" x="{cx + 22}" y="{cy + 30}">NOV 12, 2026</text>'
        f'<text class="type" x="{cx + 22}" y="{cy + 64}"># Gooseberry Falls</text>'
        f'<text class="type dim" x="{cx + 22}" y="{cy + 98}">Upper falls</text>'
        f'<text class="type dim" x="{cx + 22}" y="{cy + 118}">frozen at the edges.</text>'
        f'<text class="type dim" x="{cx + 22}" y="{cy + 138}">Ice like glass.</text>'
        # The corner that lifts: a folded triangle at the bottom right. Its final frame is flat
        # (opacity 0), so a still render shows the page lying open.
        f'<g class="peel"><path class="pagef" d="M{cx + cw} {cy + ch - 46} L{cx + cw - 46} {cy + ch} L{cx + cw} {cy + ch} Z" opacity=".001"/>'
        f'<path class="fold" d="M{cx + cw} {cy + ch - 46} L{cx + cw - 46} {cy + ch} L{cx + cw - 40} {cy + ch - 40} Z"/></g></g>'
    )
    front = (
        f'<g class="front"><svg x="{cx}" y="{cy}" width="{cw}" height="{ch}" viewBox="0 0 140 220">'
        f'<g style="--stock:{stock};--ink2c:{ink}">{cover("nbc" + ("n" if narrow else "w"), no=3, title="North Shore", art=art)}</g></svg></g>'
    )
    b = [
        f'<defs><pattern id="{dots}" width="14" height="14" patternUnits="userSpaceOnUse">'
        '<circle cx="7" cy="7" r="1.1" class="dotp"/></pattern></defs>',
        f'<rect class="wall" width="{W}" height="{H}"/>',
        f'<rect class="menubar" width="{W}" height="26"/>',
        f'<text class="mono dim small" x="{W - 18}" y="18" text-anchor="end">⇧⌘F</text>',
        f'<g class="nb">{inside}{page}{front}</g>',
        f'<text class="mono dim small" x="{18}" y="{H - 18}">{"Esc puts it away" if narrow else "⌥⌘← / ⌥⌘→ or a two-finger swipe turns the page · Esc puts it away"}</text>',
    ]
    return svg(W, H, "nbmode " + ("narrow" if narrow else "wide"), "nn" if narrow else "nw", "Notebook mode on the desktop", NB_DESC, "".join(b))


# --- The social card -------------------------------------------------------------------------------

# Light-mode values of the page's CSS variables, for still renders (rsvg has no var()).
LIGHT = {
    "--bg": "#f2f0e9", "--panel": "#faf9f5", "--ink": "#161514", "--stone": "#5f5d57",
    "--rule": "#d8d4c9", "--accent": "#d9442a", "--desk": "#e7dcc8", "--desk2": "#d9cbb0",
}


def social_card(stats: list[tuple[int, str]], version: str, kraft: tuple[str, str]) -> str:
    stock, ink = kraft
    cells = []
    for i, (n, label) in enumerate(stats):
        x = 70 + i * 160
        cells.append(
            f'<text x="{x}" y="532" font-family="Schibsted Grotesk" font-weight="650" font-size="46" fill="{LIGHT["--ink"]}">{n}</text>'
            f'<text x="{x}" y="562" font-family="JetBrains Mono" font-size="15" fill="{LIGHT["--stone"]}">{escape(label)}</text>'
        )
    face = cover("og", no=1, title="First Cairn", moving=False)
    face = face.replace('class="cv-stock"', f'fill="{stock}"').replace('class="cv-stock cv-line"', f'fill="{stock}" stroke="{ink}"')
    face = face.replace('class="cv-ink"', f'fill="{ink}"').replace('class="cv-ink cv-no"', f'fill="{ink}" font-family="Schibsted Grotesk" font-weight="700" font-size="9" letter-spacing="2.4"')
    face = face.replace('class="cv-ink cv-title"', f'fill="{ink}" font-family="Schibsted Grotesk" font-weight="700" font-size="12.5"')
    face = face.replace('class="cv-line" fill="none"', f'fill="none" stroke="{ink}"')
    grain = DEFS[DEFS.index("<filter id=\"grain\""):DEFS.index("</filter>") + 9]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
        f"<defs>{grain}</defs>"
        f'<rect width="1200" height="630" fill="{LIGHT["--bg"]}"/>'
        f'<rect x="760" width="440" height="630" fill="{LIGHT["--desk"]}"/>'
        f'<path d="M760 0V630" stroke="{LIGHT["--rule"]}"/>'
        f'<g transform="translate(70 64)" fill="{LIGHT["--ink"]}"><svg width="34" height="38" viewBox="{RYOPS_BOX}"><path d="{RYOPS_PATH}"/></svg></g>'
        f'<text x="118" y="93" font-family="Schibsted Grotesk" font-weight="650" font-size="26" fill="{LIGHT["--ink"]}">ry-ops.dev</text>'
        f'<text x="70" y="214" font-family="Schibsted Grotesk" font-weight="700" font-size="104" letter-spacing="-4" fill="{LIGHT["--ink"]}">Cairn</text>'
        f'<text x="70" y="282" font-family="Source Serif 4" font-size="34" fill="{LIGHT["--ink"]}">Notes as markers you leave behind.</text>'
        f'<text x="70" y="328" font-family="Source Serif 4" font-size="24" fill="{LIGHT["--stone"]}">A markdown notebook app for the Mac,</text>'
        f'<text x="70" y="360" font-family="Source Serif 4" font-size="24" fill="{LIGHT["--stone"]}">made like a pocket memo book. Local-first.</text>'
        f'<path d="M70 470H700" stroke="{LIGHT["--rule"]}"/>'
        + "".join(cells)
        + f'<g transform="translate(846 104) rotate(4) scale(1.86)"><rect x="4" y="8" width="140" height="220" rx="6" fill="#000" opacity=".14"/>{face}</g>'
        + f'<text x="1130" y="600" text-anchor="end" font-family="JetBrains Mono" font-size="15" fill="{LIGHT["--stone"]}">ry-ops.github.io/cairn</text>'
        + "</svg>"
    )


# --- Small line icons for the "what is it" cards ---------------------------------------------------

ICONS = {
    "file": '<path d="M12 5h14l8 8v26H12z"/><path d="M26 5v8h8"/><path class="a" d="M17 22h12M17 28h12M17 34h7"/>',
    "mac": '<rect x="6" y="9" width="32" height="22" rx="2"/><path d="M17 37h10M22 31v6"/><path class="a" d="M15 20l4 4 9-9"/>',
    "page": '<rect x="10" y="6" width="24" height="32" rx="2"/><path class="a" d="M15 15h14M15 21h14M15 27h9"/>',
    "claude": '<path d="M8 10h28v20H21l-7 6v-6H8z"/><path class="a" d="M16 20h12M24 16l4 4-4 4"/>',
}


def icon(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 44 44" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'
