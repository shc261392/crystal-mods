# Omerta: City of Gangsters — Traditional Chinese patch

Build pipeline for a zh-TW replacement patch of **Omerta: City of Gangsters**
(Steam App ID `208520`, build `157403` at extraction time).

> **Status: machine-translated draft, not human-reviewed and not yet tested
> in-game.** The pipeline, fonts and packaging are complete; the checklists in
> [`../docs/vortex-extension.md`](../docs/vortex-extension.md) are the release
> gate.

## What it produces

A Vortex-installable zip containing:

```
Local/English.hpk           rebuilt archive with translated Game.csv
Packs/Fonts.hpk             Gnuolane faces replaced with CJK-capable fonts
Packs/CommonAssets.hpk      Droid Sans faces replaced with CJK-capable fonts
Packs/NotoSansTC-OFL.txt    font licence
```

`NanumGothic.ttf` and all non-font members are preserved. The game install is
**never modified**; Vortex deploys and backs up the replaced HPKs.

## Extracted volume

| Item | Count |
| --- | ---: |
| CSV rows | 9,096 |
| Rows with text | 9,091 |
| Unique strings (deduplicated) | 6,923 |
| Source characters | 416,259 |

The CSV has 12 columns; only `Text` (column 3) is translated. It contains
custom markup such as `<color 101 0 0>`, `<VStart>/<VEnd>`, `<name>`,
`<newline>`, `%s1` placeholders and literal `\n`. All of these are protected
during translation and validated afterwards.

## Requirements

- Python 3.11+
- The game install (read-only)
- [`hpk`](https://github.com/nickelc/hpk) (`cargo install hpk`), on `PATH` or
  via `HPK=/path/to/hpk`
- OpenCC (`opencc-python-reimplemented`) for `make translate`
- fontTools **only** for regenerating fonts (`make fonts`); the generated
  subsets are committed under `assets/fonts/`

## Commands

```bash
make source GAME_DIR="/path/to/Omerta" HPK=hpk

make translate TRANSLATE_PYTHON=.venv-font/bin/python

make build GAME_DIR="/path/to/Omerta" HPK=hpk

make fontenv
make fonts GAME_DIR="/path/to/Omerta" HPK=hpk FONT_PYTHON=.venv-font/bin/python

make verify HPK=hpk
```

Output: `dist/omerta-tc-v0.1.0.zip`.

Both the HPKs and the zip are deterministic: rebuilding from the same payload
produces identical bytes.

## Translation workflow

```
translation/
├── project.json     en → zh-TW, google backend
├── source.jsonl     deduplicated units (id = sha1 prefix)
├── state.jsonl      machine / manual / status per unit
└── glossary.tsv     Prohibition-era terms and UI labels
```

`bulk_translate.py` batches strings, protects glossary terms, `<tags>`,
`%s1`-style placeholders and newlines, validates token order, and checkpoints
after each batch. `to_traditional.py` applies OpenCC `s2twp`.

Review with the shared CLI:

```bash
uv run tl status translation
uv run tl review translation --status translated
```

## Fonts

The game's `Lua/FontStyles.lua` asks for `GnuolaneRg`, `GnuolaneBd`,
`GnuolaneFreeCyrillic` and `Droid`. Seven Noto Sans TC instances are generated
(SIL OFL 1.1), renamed to those families, subset to the translated characters,
and written back into the original HPK member names:

| HPK member | Family |
| --- | --- |
| `gnuolane rg.ttf` | `GnuolaneRg` Regular |
| `gnuolane bd.ttf` | `GnuolaneRg` Bold |
| `gnuolane rg it.ttf` | `GnuolaneRg` Italic |
| `gnuolane bd it.ttf` | `GnuolaneRg` Bold Italic |
| `gnuolane_free_cyrillic.ttf` | `Gnuolane Free Cyrillic` |
| `Fonts/DroidSans.ttf` | `Droid Sans` Regular |
| `Fonts/DroidSans-Bold.ttf` | `Droid Sans` Bold |

`make build` refuses to package a translation containing characters outside
`assets/fonts/charset.txt`; run `make fonts` after adding new text.

## HPK details

- `hpk extract` is used read-only against the installed archives.
- `Local/English.hpk` contains `CurrentLanguage/Game.csv` and
  `Fonts/gnuolane_free_cyrillic.ttf`; both are preserved.
- `hpk create` uses the default Omerta compression list
  (`lst,lua,xml,tga,dds,xtex,bin,csv`). No `--cripple-lua-files`.
- `packaging` writes sorted zip entries with fixed timestamps.

## Safety

- Vortex backs up replaced files as `<file>.vortex_backup`; purge restores the
  retail HPKs.
- A rebuilt HPK from a different game build can crash at startup. Rebuild from
  the current Steam build and state that build on the mod page.
- Steam "verify integrity" overwrites a deployed HPK; purge first.
- Enable only one localization patch at a time (all replace `Local/English.hpk`).

## Known limitations

- Machine translation without human review.
- The CSV is the developer localisation table; it includes script-editor
  keyword fragments. These are translated literally and may read oddly in the
  editor.
- DLC archives are not patched. If a DLC ships its own `CurrentLanguage`, it
  needs its own rebuild.
- Font family matching (`GnuolaneRg` vs the original `Gnuolane`/`Gnuolane Rg`
  pair) is inferred from `FontStyles.lua` and full-name strings; verify menu,
  HUD, tooltip and subtitle rendering in-game.
- The subtitle voice track remains English; only text is translated.
