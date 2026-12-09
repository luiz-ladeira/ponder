# AOP-Wiki Explorer — guided tour

Everything behind the explorer's **Tour** button: the narration, the scripts that
build it, and the headless check.

## The files

| file | what it is |
|---|---|
| `ponder_tour_script.md` | **The editable source.** Beat titles, on-screen figures, dwell times, stage directions and narration. Edit this. |
| `ponder_tour_script.pdf` | The same script, print form, generated — do not edit. |
| `story.json` | The narration as data (title, subtitle, 15 beats, closing line), as parsed from the Markdown. |
| `story_md_to_json.py` | Markdown → `story.json`. Reads the `## Beat N of 15 — title` headings, the `- **On screen:**` and `- **Dwell:** N s` lines and the first plain paragraph of each beat. |
| `build_story_mock.py` | Builds the standalone review mock from the shipped explorer HTML plus `story.json`: the stage list, the spotlight patches inside `draw()`, the card deck and the closing reveal. |
| `make_tour_script_md.py` / `make_tour_script_pdf.py` | Regenerate the two script documents from the built mock, so document and tour cannot drift. |
| `port_tour_to_engine.py` | Applies the reviewed mock's tour to `frontend/src/explorer/engine.ts`: CSS, markup, the `draw()` patches and the director, rewritten for the engine's `byId`/`qsa`/`on()` conventions and `pex-` ids. Run once; it refuses to run twice. |
| `harness_engine.js` | The same stub pointed at `engine.ts` itself — strips the `export` keywords, mounts the module against the real release JSON and steps the tour, so the shipped code is checked, not only the mock. |
| `harness_story.js` | Node DOM/canvas stub. Runs the explorer headless, steps every beat and reports what was actually painted (`global.__REC` records `fillStyle`/`strokeStyle`). There is no browser in the build sandbox, so this is the only pre-delivery check. |

## Editing the narration

```bash
python story_md_to_json.py          # ponder_tour_script.md -> story.json
python build_story_mock.py          # rebuild the review mock
python make_tour_script_md.py       # regenerate the Markdown
python make_tour_script_pdf.py      # regenerate the PDF
node -e "require('./harness_story.js')"   # smoke-check
```

The `- **Stage:**` lines are descriptive only; they are not read back. Changing one
is a request for a code change, not a change in itself.

## Where the tour lives in the app

`frontend/src/explorer/engine.ts` — ported from the mock by `port_tour_to_engine.py`,
with `pex-` prefixed ids, `byId`/`qsa` lookups, window listeners bound through `on()`
and the timers cancelled from the unmount cleanup. The narration is a `TOUR` constant
inside `mountExplorer`; to change the words, edit the Markdown, rebuild the mock and
re-run the port against a clean engine, rather than editing the constant by hand.

Checked headless after the port with `harness_engine.js`: 15 beats, the colour beats
painting 405 green / 367 amber / 1,609 pale red, the relationship cards opening on
KER 1977, 1718 and 2548, Restart, Exit and a clean unmount. `npx tsc --noEmit` passes.

## What the beats show

Fifteen beats: the whole release; AOP 478 (deposition of energy → cataracts, endorsed,
22 of 22 relationships assessed); KER 1977 written through; KER 1718 part written;
KER 2548 still to be written; the whole map again; the three assessment states in
colour, one beat each; the three donuts one at a time; both bar panels; the newest
release in close-up with the "Ponder can help here" card; what Ponder adds; and the
closing reveal, where every relationship lights green once from the centre outwards
and the unconnected key events sparkle in last.

Every figure spoken in the tour is measured from the AOP-Wiki release of 2026-10-01
as the explorer loads it, or from its 35-release census; the sources are listed at
the end of the script.
