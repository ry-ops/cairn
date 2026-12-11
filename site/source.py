"""Read everything the site says from the repository: README.md, CHANGELOG.md, package.json and
the app's own source (cover presets, editions, stickers, merit badges, the sample vault, the MCP
server). Standard library only. Every reader fails loudly with the name of what it couldn't find,
so a change in the repository breaks the build instead of shipping a gap or a stale fact.
"""

from __future__ import annotations

import json
import re
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def need(cond: object, what: str) -> None:
    if not cond:
        raise SystemExit(f"site/source.py: {what}")


# --- Markdown files ----------------------------------------------------------------------------


@cache
def readme() -> str:
    return (ROOT / "README.md").read_text()


@cache
def changelog() -> str:
    return (ROOT / "CHANGELOG.md").read_text()


def sections(md: str) -> tuple[str, dict[str, str]]:
    """The text before the first '## ' heading, and each '## ' section's body by heading."""
    parts = re.split(r"^## (.+)$", md, flags=re.M)
    out: dict[str, str] = {}
    for title, body in zip(parts[1::2], parts[2::2]):
        out[title.strip()] = body.strip().removesuffix("---").strip()
    return parts[0], out


def section(name: str) -> str:
    _, s = sections(readme())
    need(name in s, f"README.md has no '## {name}' section")
    return s[name]


@cache
def version() -> str:
    v = json.loads((ROOT / "package.json").read_text())["version"]
    m = re.search(r"\*\*Version ([\d.]+)\*\*", readme())
    need(m and m.group(1) == v, f"README says version {m and m.group(1)}, package.json says {v}")
    return v


@cache
def intro() -> dict[str, str]:
    """The README's top: tagline, one-line summary, pronunciation and the intro paragraph."""
    top, _ = sections(readme())
    m = re.search(r"<b>(.+?)</b><br>\s*(.+?)\n", top)
    need(m, "README lost its tagline (<b>…</b><br> summary)")
    pron = re.search(r"^(\*\*Cairn\*\* is pronounced .+)$", top, re.M)
    need(pron, "README lost the pronunciation line")
    para = re.search(r"^(Every page is a plain .+)$", top, re.M)
    need(para, "README lost its intro paragraph (Every page is a plain .md file…)")
    return {"tagline": m.group(1), "summary": m.group(2).strip(), "pronounce": pron.group(1), "about": para.group(1)}


# --- Markdown structure helpers --------------------------------------------------------------


def table(md: str) -> list[list[str]]:
    """Rows of the first Markdown table in md, header row first, separator dropped."""
    rows: list[list[str]] = []
    for line in md.splitlines():
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if not all(re.fullmatch(r":?-+:?", c) for c in cells):
            rows.append(cells)
    need(len(rows) > 1, "a README table is missing")
    return rows


def fences(md: str) -> list[tuple[str, str]]:
    """Every fenced code block in md as (language, code)."""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^```(\w*)\n(.*?)\n```", md, re.S | re.M)]


def install_steps() -> list[tuple[str, str]]:
    """The numbered Install steps as (bold title, the rest of the step)."""
    out = re.findall(r"^\d+\. \*\*(.+?)\*\*\s*(.*)$", section("Install"), re.M)
    need(len(out) >= 3, "README Install lost its numbered steps")
    return [(t.rstrip("."), rest) for t, rest in out]


# --- package and changelog -------------------------------------------------------------------


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


@cache
def last_commit_date() -> str:
    """dateModified and lastmod come from the last commit, so rebuilding a commit gives the same
    files. Outside a git checkout, the version's release date in CHANGELOG order is unknown, so
    the build says so instead of inventing one."""
    d = git("log", "-1", "--format=%cs")
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d), "can't read the last commit's date (run the build in the git checkout)")
    return d


@cache
def shallow() -> bool:
    return git("rev-parse", "--is-shallow-repository") != "false"


@cache
def releases() -> list[dict]:
    """CHANGELOG.md versions, newest first: version, title, Markdown body, and the date the
    version's heading first reached main (from git history; None in a shallow clone)."""
    out = []
    for m in re.finditer(r"^## ([\d.]+) — ([^\n]+)\n(.*?)(?=^## |\Z)", changelog(), re.S | re.M):
        v, title, body = m.group(1), m.group(2).strip(), m.group(3).strip()
        when = None
        if not shallow():
            first = git("log", "--reverse", "--format=%cs", f"-S## {v} —", "--", "CHANGELOG.md").splitlines()
            when = first[0] if first else None
        out.append({"version": v, "title": title, "body": body, "date": when})
    need(out, "CHANGELOG.md has no '## X.Y.Z — Title' sections")
    need(out[0]["version"] == version(), f"CHANGELOG's newest version is {out[0]['version']}, package.json says {version()}")
    return out


# --- The app's own source --------------------------------------------------------------------


def _js_literal(text: str) -> object:
    """A JavaScript object/array literal (double-quoted strings, bare keys, trailing commas) as
    Python data. Enough for the plain data tables in src/; anything cleverer fails the build."""
    strings: list[str] = []

    def stash(m: re.Match) -> str:
        strings.append(m.group(0))
        return f"\x00{len(strings) - 1}\x00"

    s = re.sub(r'"(?:[^"\\]|\\.)*"', stash, text)
    s = re.sub(r"//[^\n]*", "", s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', s)
    s = re.sub(r",(\s*[}\]])", r"\1", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: strings[int(m.group(1))], s)
    return json.loads(s)


def _array_after(text: str, marker: str) -> str:
    """The array literal assigned after `marker` (the first '[' after the next '=')."""
    i = text.index(marker) + len(marker)
    i = text.index("[", text.index("=", i) if "=" not in marker else i)
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c == '"':
            j += 1
            while text[j] != '"':
                j += 2 if text[j] == "\\" else 1
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return text[i : j + 1]
        j += 1
    raise SystemExit(f"site/source.py: unbalanced array after {marker!r}")


@cache
def editions() -> list[dict]:
    """Kraft edition colors (src/covers.ts): name, label, stock, ink."""
    data = _js_literal(_array_after((SRC / "covers.ts").read_text(), "export const EDITIONS"))
    need(isinstance(data, list) and data and all({"name", "label", "stock", "ink"} <= set(e) for e in data), "src/covers.ts EDITIONS changed shape")
    return data


def edition(name: str) -> dict:
    return next((e for e in editions() if e["name"] == name), editions()[0])


@cache
def presets() -> list[dict]:
    """The four printed cover styles and their colorways (src/cover-presets/index.ts), each with
    its SVG text read from the same folder."""
    data = _js_literal(_array_after((SRC / "cover-presets" / "index.ts").read_text(), "export const PRESETS"))
    need(isinstance(data, list) and len(data) >= 4, "src/cover-presets/index.ts PRESETS changed shape")
    for p in data:
        p["svg"] = (SRC / "cover-presets" / f"{p['id']}.svg").read_text()
        for c in p["colorways"]:
            need({"id", "label", "swap", "plate"} <= set(c), f"colorway {p['id']}/{c.get('id')} changed shape")
    return data


def readme_styles() -> list[tuple[str, str]]:
    """The README's '*Name*: description.' list of printed styles."""
    out = re.findall(r"^\s+- \*(.+?)\*: (.+)$", section("Covers worth looking at"), re.M)
    need(len(out) >= 4, "README lost its list of printed cover styles")
    return out


@cache
def stickers() -> list[dict]:
    """Cairn's sticker sheet in display order (src/stickers/index.ts ORDER), with each label
    from its '<!-- sticker: … -->' comment."""
    order = _js_literal(re.search(r"const ORDER = (\[.*?\]);", (SRC / "stickers" / "index.ts").read_text(), re.S).group(1))
    files = {p.stem: p.read_text() for p in sorted((SRC / "stickers").glob("*.svg"))}
    need(set(order) == set(files), f"sticker ORDER and SVG files differ: {sorted(set(order) ^ set(files))}")
    out = []
    for sid in order:
        m = re.search(r"<!-- sticker: (.+?) -->", files[sid])
        out.append({"id": sid, "label": m.group(1) if m else sid.replace("-", " "), "svg": files[sid]})
    return out


def _template(text: str, i: int) -> tuple[str, int]:
    """The template literal that starts at text[i] (a backtick), honouring nested ${…} and
    nested template literals. Returns its raw inside and the index after it."""
    assert text[i] == "`"
    j, depth = i + 1, 0
    while True:
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if depth == 0 and c == "`":
            return text[i + 1 : j], j + 1
        if c == "$" and text[j + 1] == "{":
            depth += 1
            j += 2
            continue
        if depth and c == "}":
            depth -= 1
        elif depth and c == "`":
            _, j = _template(text, j)
            continue
        j += 1


@cache
def badges() -> list[dict]:
    """The twelve merit badges (src/badges.ts): id, name, how it's earned, and the patch spec with
    its icon markup evaluated. Only the expressions badges.ts uses today are understood (CAIRN,
    num(), and one .map over a literal list); anything new fails the build."""
    text = (SRC / "badges.ts").read_text()
    cairn_m = re.search(r"const CAIRN = `([^`]*)`;", text)
    num_m = re.search(r"const num = \(n: string, y = (\d+)\) =>\s*`([^`]*)`;", text)
    need(cairn_m and num_m, "src/badges.ts lost CAIRN or num()")
    cairn, num_y, num_t = cairn_m.group(1), int(num_m.group(1)), num_m.group(2)

    def num(n: str, y: int = num_y) -> str:
        return num_t.replace("${y}", str(y)).replace("${n}", n)

    def evaluate(tpl: str) -> str:
        out, i = [], 0
        while i < len(tpl):
            if tpl.startswith("${", i):
                j, depth = i + 2, 1
                while depth:
                    if tpl[j] == "`":
                        _, j = _template(tpl, j)
                        continue
                    depth += {"{": 1, "}": -1}.get(tpl[j], 0)
                    j += 1
                out.append(expr(tpl[i + 2 : j - 1].strip()))
                i = j
            else:
                out.append(tpl[i])
                i += 1
        return "".join(out)

    def expr(e: str) -> str:
        if e == "CAIRN":
            return cairn
        m = re.fullmatch(r'num\("(\d+)"(?:,\s*(\d+))?\)', e)
        if m:
            return num(m.group(1), int(m.group(2) or num_y))
        m = re.fullmatch(r"\[([\d,\s]+)\]\.map\(\(i\) => `(.*)`\)\.join\(\"\"\)", e, re.S)
        if m:
            parts = []
            for i in (int(x) for x in m.group(1).split(",")):
                parts.append(re.sub(r"\$\{([\d\s+*i-]+)\}", lambda k: str(eval(k.group(1), {"__builtins__": {}}, {"i": i})), m.group(2)))
            return "".join(parts)
        raise SystemExit(f"site/source.py: badges.ts uses an expression the site can't draw: {e!r}")

    start = text.index("export const BADGES")
    out = []
    for m in re.finditer(r'id: "([^"]+)", name: "([^"]+)", how: "([^"]+)"', text[start:]):
        at = start + m.end()
        p = text.index("patch:", at)
        spec = {k: re.search(rf'{k}: "([^"]+)"', text[p : p + 400]).group(1) for k in ("shape", "ground", "border", "thread")}
        ic = text.index("icon:", p) + len("icon:")
        while text[ic] in " \n":
            ic += 1
        if text[ic] == "`":
            raw, _ = _template(text, ic)
            spec["icon"] = evaluate(raw)
        else:
            ident = re.match(r"\w+", text[ic:]).group(0)
            need(ident == "CAIRN", f"badge {m.group(1)} has an icon the site can't read: {ident}")
            spec["icon"] = cairn
        out.append({"id": m.group(1), "name": m.group(2), "how": m.group(3), "patch": spec})
    need(len(out) >= 10, "src/badges.ts BADGES changed shape")
    return out


@cache
def sample_vault() -> list[dict]:
    """The sample shelf that the browser preview builds in src/store.ts: title, edition number,
    edition color, paper and cover, in shelf order."""
    text = (SRC / "store.ts").read_text()
    out = []
    for m in re.finditer(r'seed\("(\d{4})-[\w-]+", (\{[^}]*\})', text):
        meta = _js_literal(m.group(2))
        out.append({"edition": int(m.group(1)), **meta})
    more = _js_literal(_array_after(text, "const more: [string, Partial<NotebookMeta>][] ="))
    first = len(out) + 1
    for i, (title, meta) in enumerate(more):
        out.append({"title": title, "edition": first + i, **meta})
    for b in out:
        b.setdefault("color", "kraft")
        b.setdefault("cover", "kraft-classic")
        b.setdefault("paper", "graph")
    need(len(out) > 8 and out[0]["title"] == "First Cairn", "src/store.ts sample vault changed shape")
    return out


@cache
def sample_welcome() -> str:
    """The welcome note's first lines in the sample vault."""
    text = (SRC / "store.ts").read_text()
    m = re.search(r"# Welcome\\n\\n(.+?)\\n\\n(.+?)\\n", text)
    need(m, "src/store.ts lost the sample welcome note")
    return m.group(1) + " " + m.group(2)


@cache
def papers() -> list[str]:
    m = re.search(r'export type Paper = ((?:"\w+"\s*\|?\s*)+);', (SRC / "store.ts").read_text())
    need(m, "src/store.ts lost the Paper type")
    return re.findall(r'"(\w+)"', m.group(1))


@cache
def mcp_tools() -> list[str]:
    """Tool names the MCP server registers, read from src-tauri/src/bin/cairn-mcp.rs."""
    text = (ROOT / "src-tauri" / "src" / "bin" / "cairn-mcp.rs").read_text()
    names = sorted(set(re.findall(r'"(cairn_[a-z_]+)"', text)))
    need(names, "cairn-mcp.rs registers no cairn_* tools")
    return names


def readme_tools() -> list[tuple[list[str], str]]:
    """The README's MCP tool table as ([tool names], what it does), checked against the server."""
    rows = table(section("Claude can read it"))[1:]
    out = [(re.findall(r"`(cairn_[a-z_]+)`", r[0]), r[1]) for r in rows]
    named = sorted(n for names, _ in out for n in names)
    need(named == mcp_tools(), f"README tool table {named} doesn't match cairn-mcp.rs {mcp_tools()}")
    return out
