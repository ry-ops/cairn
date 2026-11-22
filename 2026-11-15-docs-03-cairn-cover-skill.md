---
title: "cairn-cover skill"
tags: [cairn, docs]
source: .claude/skills/cairn-cover/SKILL.md
imported: 2026-11-15
publish: false
---

> Design custom cover art and a matching pin-back button for a Cairn notebook in a hand-drawn, watercolor, letterpress or monoprint (gel-plate) style, as safe self-contained SVGs, and install them into the vault. Use when the user wants to customize, design, redo or "make art for" a Cairn notebook cover or corkboard button, or mentions one of those print or illustration styles for a notebook.

# Cairn cover

Make one-of-a-kind cover art for a Cairn notebook, in the spirit of Field Notes' quarterly editions: crafted, seasonal, rooted in a place. Like an edition that ships with a set of buttons, each notebook gets a **matched pair**: `cover.svg` (drawn behind the app's edition number and title plate) and `button.svg` (the 1″ pin-back button that represents the notebook on the corkboard). The user can also ask for just a new button.

Styles (each recipe file has the techniques, palettes and pitfalls):

| Style | Feel | Recipe |
|---|---|---|
| `hand-drawn` | Pen-and-ink field sketch: wobbly line, hatching, notes in the margin | [[Cover recipe: hand-drawn]] |
| `watercolor` | Wet washes, bleeding edges, pigment rims, cold-press tooth | [[Cover recipe: watercolor]] |
| `letterpress` | 1–3 spot inks, salty coverage, impression bite, misregistration, blind deboss | [[Cover recipe: letterpress]] |
| `monoprint` | Gel-plate pulls: brayer streaks, ghost prints, torn collage layers (cf. FN "Hunter's Moon") | [[Cover recipe: monoprint]] |

Worked examples, one cover and one button per style, are the built-in presets in `src/cover-presets/` (`<style>.svg`, `<style>.button.svg`). Read both for your style before drawing. Don't copy them; they show technique and scale.

## Workflow

1. **Find the notebook.** The vault path is in `~/Library/Application Support/dev.ry-ops.cairn/config.json` (`vault_path`). Notebooks live at `<vault>/notebooks/<NNNN-slug>/notebook.yml`. If the user didn't name one, list them and ask.
2. **Find the subject.** Read `notebook.yml` (title, `color`, `paper`) and skim a few notes in the folder for motifs: places, weather, season, gear. A cover is better when it's about *this* notebook (e.g. Lake Superior shoreline, a ridge cairn, a harvest moon) than generic. Respect the user's style choice; if none was given, offer the four with one line each.
3. **Plan before drawing.** Write down, in 3–5 lines:
   - subject and composition
   - palette: hex values; at most 3 spot inks for letterpress
   - which edition `color` the label plate should use (see "Label plate")
   - an optional `ruling` hex that echoes the art (e.g. ochre lines for an autumn cover)
4. **Draw the cover**, then **the button**, following the canvas contracts below and the style recipe. The button is the cover's motif distilled: same palette and technique, one bold shape.
5. **Validate both**: `python3 -I .claude/skills/cairn-cover/scripts/check_cover.py cover.svg button.svg`. Fix every error.
6. **Look at them**: `.claude/skills/cairn-cover/scripts/preview.sh cover.svg button.svg` renders PNGs through macOS QuickLook (the same WebKit engine the app uses). Open the PNGs and critique them against the checklist below. Iterate at least once. Don't install art you haven't looked at.
7. **Install**:
   - Save as `<vault>/notebooks/<id>/cover.svg` and `button.svg`. If either already exists, keep it as `cover-prev.svg` / `button-prev.svg` unless the user says to replace it.
   - Edit `notebook.yml`: set `cover: cover.svg` and `button: button.svg`, plus `color:` and `ruling:` if you chose them. Change only those lines; keep the comments and other keys (`pin:` is the button's spot on the corkboard; leave it).
   - Tell the user to reopen the notebook (or restart Cairn) to see it. They can save a cover they love to the shared library from the cover picker (Cairn copies both files to `<vault>/covers/`). Don't commit or push the vault unless asked.

## Canvas contract

- `viewBox="0 0 350 550"` (3.5 × 5.5, pocket-notebook proportions). No width or height attributes are needed.
- Full bleed: paint the whole canvas. Wrap everything in `<g clip-path="url(#page)">` with `<clipPath id="page"><rect width="350" height="550"/></clipPath>`, so filters and overhangs never leak past the edge.
- **The app overlays these zones, so keep them calm** (no focal detail, no strong edges):
  - **Edition number**, top-left: `x 30–160, y 30–80`
  - **Label plate**: `x 35–315, y 370–495`. The title is printed here on a plate in the edition's stock color.
  - **Spine**, left edge: `x 0–18`. The app adds a spine shadow and two staples.
- Put the focal subject in the band `y 90–360`. The bottom band below the label (`y 500–550`) suits a small ornament.

## Button contract

- `viewBox="0 0 200 200"`. Wrap the art in `<g clip-path="url(#disc)">` with `<clipPath id="disc"><circle cx="100" cy="100" r="100"/></clipPath>`.
- The app adds the gloss, the rolled edge and the drop shadow, and rotates the art a little. Don't draw any of those.
- **One bold motif**, readable at about 60 px across: a moon, a bird, a cairn, a lighthouse, a pine. Keep it inside `r ≈ 80` from the centre (the rolled edge darkens the rim) and fill the whole disc with ground texture.
- No text. The title appears on masking tape when you hover the button.
- Same palette and filters as the cover, scaled down: displacement 0.5–0.7× the cover's, turbulence frequency about 1.5–2× (the button is smaller).
- If the user asks for just a button, read the existing `cover.svg` first so the pair still matches.

## Hard rules

- **Self-contained and inert.** No `<script>`, no `on*=` attributes, no `<foreignObject>`, no `<image>`, no external `href`/`url()`, no `@import`, no web fonts. The validator enforces this.
- **No text.** The app draws the title and number in Futura; fonts aren't available inside the art anyway. Glyph-like ornaments drawn as paths are fine.
- **Original art only.** Take inspiration from Field Notes editions' *craft* (gel-plate monoprint, spot-color letterpress, watercolor field guides) but never reproduce their artwork, logos, wordmark, layouts or edition designs, nor any other artist's work. Draw it yourself.
- **Size**: aim under 40 KB; the hard limit is 150 KB. Effects come from SVG filters (`feTurbulence`, `feDisplacementMap`, lighting), not thousands of paths.
- **Distinct seeds** for each filter's `feTurbulence`, so textures don't line up into visible patterns.
- Keep filter regions tight (`x="-10%" … width="120%"`). Huge regions render slowly in the shelf.

## Label plate

The label plate uses the notebook's edition `color` (`src/covers.ts`): kraft `#c49a6c`, blaze `#e0662f`, pine `#3f5b45`, lake `#2f4f6b`, birch `#e9e2d0`, graphite `#34363a`, cherry `#9b2d30`. Pick the one that sits best on the art. Light art usually wants `birch`; dark art wants a mid or dark plate.

## Critique checklist (look at the PNG)

- Does it read at shelf size (about 70 px wide)? Squint: one clear focal shape, value contrast between sky, subject and ground.
- Does the button read at corkboard size (about 60 px)? Is it obviously the same edition as the cover?
- Does it look made by hand and press, not vector-clean? (Texture, wobble, ink variance.)
- Is the style convincing? Each recipe lists its tells; check them.
- Are the safe zones calm? Would the title plate and number sit cleanly?
- Is the palette 2–5 colors and in harmony with the edition plate?
- Any filter artifacts: hard rectangular filter edges, banding, displacement tearing at the canvas edge?
