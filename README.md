<p align="center">
  <img src="docs/readme/hero.svg" width="880" alt="Cairn: notebook covers fan out on a kraft desk while a cairn stacks itself, stone by stone, on the front cover.">
</p>

<p align="center">
  <b>Notes as markers you leave behind.</b><br>
  A markdown notebook app for the Mac, made like a pocket memo book.
</p>

**Cairn** is pronounced ***KARN***. It's named for the stacks of stones that mark a trail.

Every page is a plain `.md` file in a folder you choose, so your notes are yours: open them in any editor, back them up anywhere, keep them forever. On top of those files, Cairn gives you a notebook worth picking up. It has kraft covers that animate as they arrive, paper you can choose, a notebook that sits on your desktop and turns its pages, stickers and merit badges, and an iA Writer-style editor at its core. It's local-first: your notes stay on your Mac.

**Version 0.20.0** · [What's new](CHANGELOG.md) · [Download](https://github.com/ry-ops/cairn/releases/latest) · MIT

## Install

Cairn is a Mac app, built for Apple silicon and Intel Macs.

1. **Download** the disk image from the [latest release](https://github.com/ry-ops/cairn/releases/latest): `Cairn_…_aarch64.dmg` for Apple silicon (M1 and later), or `Cairn_…_x64.dmg` for Intel.
2. **Open the disk image** and drag **Cairn** into **Applications**.
3. **Allow Cairn in Privacy & Security.** Open Cairn once. macOS will block it, because Cairn isn't signed by an Apple developer account yet. Then go to **System Settings → Privacy & Security**, scroll down to the message about Cairn, and click **Open Anyway**. Confirm, and Cairn opens. You only do this once.
4. **Choose a folder for your vault.** An empty folder starts you off with a *First Cairn* notebook and a welcome note.

**Updates come to you.** From 0.18.0, Cairn checks for a new release when it opens, and from **Cairn → Check for Updates…**. *Update and Restart* downloads it, checks its signature against Cairn's updater key, swaps it in and reopens. No disk image, and no Privacy & Security step again.

> [!IMPORTANT]
> **macOS will block Cairn the first time you open it.** That's expected for an app that isn't notarized by Apple yet. Allow it in **System Settings → Privacy & Security → Open Anyway**. If macOS instead says *"Cairn is damaged and can't be opened"* (versions before 0.14.2 could do that), run this once in Terminal, then open Cairn again:
> ```sh
> xattr -dr com.apple.quarantine /Applications/Cairn.app
> ```

Prefer to build it yourself? See [Develop](#develop).

---

## The editor

<img src="docs/readme/editor.svg" width="880" alt="The Cairn window: a shelf of covers, the notes in Trail Log, and a graph-paper page where a note types itself, then focus mode dims everything but the sentence being written.">

Three columns, like a writing app should have: your shelf of notebooks, the notes in the open one, and the page.

- **An iA Writer-style editor** (CodeMirror 6). Markdown stays visible but quiet, in a typewriter face.
- **Focus mode** (⌘D) dims everything but the sentence or paragraph you're on. **Typewriter mode** (⇧⌘T) keeps your line in the middle of the page.
- **Autosave**, word count and reading time in the status bar. ⌘\ hides the sidebars when you want just the page.

## Paper and type

<img src="docs/readme/paper.svg" width="880" alt="Four pages side by side: graph, ruled, dot grid and blank, each with a line that writes itself. The ruled page switches to ochre ruling, and the blank page is written in the Rock Salt hand.">

- **Graph, ruled, dot grid or blank.** Each notebook has its own paper (the *Paper* chip under its title), and any page can change it with `paper:` in its frontmatter.
- **Ruling ink** to match a cover: `ruling: "#c98a3a"` in `notebook.yml`.
- **Two faces:** the typewriter face, or **Rock Salt**, a paint-marker hand. The inside front cover is always written in Rock Salt.

## Your shelf

<img src="docs/readme/shelf.svg" width="880" alt="A row of notebook covers. One is picked up and dragged into a new place while the others make room, then the notebook menu opens with Change cover and Move to Trash.">

- **Drag to reorder.** The others make room as you drag, and the shelf scrolls when you reach its edge. The order is saved in `shelf.yml`.
- **The ⋯ menu** (or right-click a cover) changes the cover or moves it to the vault's `.trash/` folder, where you can restore it.
- **All Notebooks** (⌘0): every cover in a grid, sorted by shelf order, number, A–Z or most recent, with a filter as you type.

## Covers worth looking at

<img src="docs/readme/covers.svg" width="880" alt="Twelve notebook covers arrive one after another and play their motion: a monoprint sun, a watercolor lake with a lighthouse, a pen sketch of a ridge drawing itself, a letterpress pine forest, and kraft covers where a cairn stacks itself.">

Pocket notebooks are half about the covers, so Cairn takes them seriously.

- **Kraft covers** in seven edition colors, with an edition number and a title plate, two staples on the spine, and a cairn that stacks itself stone by stone. Its top stone nearly topples, rocks back and settles.
- **Four printed styles**, each in several colorways:
  - *Hunter's Field*: a gel-plate monoprint.
  - *North Shore*: watercolor washes.
  - *Ridge Sketch*: pen and ink.
  - *Pine Press*: spot-color letterpress.
- **Each cover moves once.** It plays its motion as it arrives (washes laid down, the pen drawing, ink landing in register, a sun rising), then holds still. Nothing moves while you write.
- **Your own covers:** any SVG, saved to a library that every notebook can use.
- **Original art from Claude:** the `cairn-cover` skill for [Claude Code](https://claude.com/claude-code) reads a notebook's notes for motifs, then draws and installs an original cover in one of the four styles.

## Notebook mode

<img src="docs/readme/notebook-mode.svg" width="880" alt="On the macOS desktop a North Shore notebook drops into place, its cover opens onto a kraft inside cover with the title and contents written in marker, and a two-finger swipe turns the page.">

**⇧⌘F puts the notebook on your desktop**: a borderless notebook, cover first, then the open spread.

- **The inside cover is written by hand:** the edition number, the title, the date it was started, and a table of contents.
- **Turn pages** with a two-finger swipe or ⌥⌘← / ⌥⌘→. Esc puts it away.

## Links and search

<img src="docs/readme/links-search.svg" width="880" alt="Typing [[Spli suggests Split Rock and completes the link, a Linked from 2 panel lists the notes that link here, and a search for switchb finds switchbacks in three notes across two notebooks.">

- **`[[Wikilinks]]`** by title, with autocomplete as you type `[[`.
  - The `[[Notebook/Title]]`, `[[Title|alias]]` and `[[Title#Heading]]` forms work too.
  - ⌘-click follows a link. A link to a note that doesn't exist yet starts that note.
- **Backlinks:** *Linked from N* lists every note that points here, with the line it's on.
- **⌘K searches every notebook** as you type. It handles prefixes (`switchb` finds *switchbacks*) and phrases, and ranks title matches first. The index is SQLite FTS5, kept in memory, so it never touches your vault.
- **The links stay plain text**: the same `[[…]]` that Obsidian and other tools read.

## Stickers and merit badges

<img src="docs/readme/stickers-badges.svg" width="880" alt="Die-cut stickers fly from a sheet of fifteen onto a notebook page, the Trailhead merit badge stitches itself in, and a sash shows all twelve embroidered patches, some earned and some still faded.">

- **A sheet of die-cut stickers** for pages and covers: cairn, compass, pine, peaks, moon, sun, lightning, lake wave, canoe, tent, campfire, camp mug, trail blaze, gold star and *field tested*.
  - Each one lands at a slight tilt, and you peel it off by dragging it away.
  - Add your own SVGs, and Cairn gives them the white die-cut edge.
- **Twelve merit badges**, embroidered patches earned from what's in your vault:
  - the first, tenth and fiftieth note, and five notebooks;
  - ten links, and a link from one notebook into another;
  - a seven-day streak, all four seasons and ten thousand words;
  - five stickers, an original cover, and a vault kept safe in iCloud Drive.

  A new one stitches itself in at the bottom of the window.

## A vault that sets itself up

<img src="docs/readme/setup.svg" width="880" alt="Choosing an empty folder opens a First Cairn notebook with a welcome note. In the Backup sheet, one checkbox keeps a copy of the notes in iCloud Drive, and Back up now copies them.">

- **Pick an empty folder**, and your first notebook is waiting with a note on how everything works.
- **Local-first.** Your notes are files in that folder and never leave your Mac unless you put the folder somewhere that syncs. Cairn has no account, no server and no sync service of its own.
- **iCloud Drive, if you want it:** a vault in iCloud Drive is backed up and on your other Macs. A vault anywhere else can keep a one-way backup copy in iCloud Drive/Cairn Backup: vault card → *Backup…*.

## Claude can read it

<img src="docs/readme/mcp.svg" width="880" alt="In a terminal, Claude answers a question about the ridge loop with cairn_search, then adds today's trail conditions with cairn_append, and the two new lines appear in the note in Cairn.">

`cairn-mcp` is a local [MCP](https://modelcontextprotocol.io) server that lets Claude search, read and add to your notes. **It only adds; it can't edit or delete anything.**

```sh
cd src-tauri && cargo build --release --bin cairn-mcp
claude mcp add cairn -- "$PWD/target/release/cairn-mcp"
```

| Tool | What it does |
|---|---|
| `cairn_notebooks` / `cairn_notes` | List notebooks; list a notebook's notes |
| `cairn_search` | Full-text search, same rules and ranking as ⌘K |
| `cairn_read` | A note's markdown, by title or file name |
| `cairn_backlinks` | Notes that `[[link]]` to a note, with the linking line |
| `cairn_create_note` | Start a note (dated today, title as heading, optional body) |
| `cairn_append` | Add markdown to the end of a note |

It uses the same vault as the app (from Cairn's settings, `--vault <path>` or `CAIRN_VAULT`). When you come back to Cairn, the note shows what Claude added.

---

## Keys

| Key | Action |
|---|---|
| ⌘N / ⇧⌘N | New note / new notebook |
| ⌘D | Focus mode: off → sentence → paragraph |
| ⇧⌘T | Typewriter scrolling |
| ⌘\ | Hide or show the sidebars |
| ⇧⌘F | Notebook mode: the notebook on your desktop |
| ⌥⌘← / ⌥⌘→, two-finger swipe | Turn the page (in notebook mode) |
| ⌘0 | All Notebooks |
| ⌘K | Search every notebook |
| ⌘S | Save now (notes also autosave) |
| ⌘-click / ⌘↩ on a `[[link]]` | Follow it, or start the note it names |
| Esc | Leave notebook mode or All Notebooks |

## Your files

```
Cairn/                         your vault: any folder
  shelf.yml                    the order of the shelf
  badges.yml                   merit badges earned, with dates
  covers/                      your cover library
  stickers/                    your own stickers
  notebooks/
    0001-first-cairn/
      notebook.yml             title, color, paper, ruling, cover, stickers
      cover.svg                an original cover (optional)
      2026-11-16-welcome.md    one note: frontmatter, then markdown
```

- **`notebook.yml` keys:** `cover`, `color` (the title plate), `paper`, `ruling` and `stickers`. Versions before 0.20.0 also wrote `repo`, `repo_path` and `repo_branch`; they're dropped the next time the notebook is saved.
  - `cover` can be `kraft-classic`, a preset, `<preset>/<colorway>`, `cover.svg` or `lib:<name>`.
- **Note frontmatter:** `title`, `tags`, `stickers` and `paper`.
- **Derived data stays out of the vault:** the search index lives in memory, so there's nothing extra in your folder to back up.

## Develop

Requires Rust (rustup), Node 24 and pnpm 10.

```sh
pnpm install
pnpm tauri dev                     # desktop app, hot reload
pnpm dev                           # browser preview with an in-memory sample vault
pnpm test                          # link tests and Rust tests
pnpm tauri build --bundles app     # src-tauri/target/release/bundle/macos/Cairn.app
python3 docs/readme/build.py       # redraw this README's animations
```

```
src/                    React + CodeMirror 6 frontend
  editor/               focus mode, typewriter mode, markdown theme
  components/           covers, shelf, notebook mode, sheets, stickers, badges
  cover-presets/        the built-in covers and their colorways
  store.ts              Tauri IPC, or an in-memory vault for the browser
src-tauri/src/
  vault.rs              the vault on disk (path-safe, atomic writes, .trash)
  backup.rs             the iCloud backup copy
  search.rs             SQLite FTS5 index
  bin/cairn-mcp.rs      the MCP server
docs/design/            the design guide: type, covers, colorways
```

If you have iA Writer's open-source fonts installed (iA Writer Duo or Duospace), the editor uses them automatically. See [the design guide](docs/design/cairn-specimen.html) for the type, the cover styles and the colorways.

## Releases

Each version on `main` is a release: the Release workflow tags `v<version>`, publishes the notes from [CHANGELOG.md](CHANGELOG.md), and attaches disk images for Apple silicon and Intel Macs.

## License

[MIT](LICENSE). Rock Salt is licensed under Apache-2.0 and bundled through Fontsource.
