# Fallen Enchantress: Legendary Heroes — Traditional Chinese patch

Build pipeline for a zh-TW replacement patch of **Fallen Enchantress: Legendary
Heroes** (Steam App ID `228260`, build `9573013` at extraction time).

> **Status: machine-translated draft, not human-reviewed.** In-game verified
> 2026-12-03: main menu, 劇情模式 selection and the new-game screen render
> correctly after the CP950 fixes. Full gameplay screens (tooltips, quests,
> combat log) and font metrics still need the checklist in
> [`../docs/vortex-extension.md`](../docs/vortex-extension.md).

## What it produces

A Vortex-installable zip (also usable as a manual overlay) containing:

```
data/English/**.xml          translated XML, re-written as UTF-8
data/English/elemental.str   translated string table, UTF-8 + CRLF
Fonts/NotoSansTC-*.ttf       OFL Noto Sans TC subsets
Fonts/Register.ini           registers the two CJK faces
Fonts/NotoSansTC-OFL.txt     font licence
FontSwap.ini                 remaps every game face to Noto Sans TC
```

The game install is **never modified** by the build. Vortex performs the
deployment and keeps `.vortex_backup` copies of replaced files.

## Extracted volume

| Item | Count |
| --- | ---: |
| XML files scanned | 1,866 |
| XML files with translatable elements | 1,814 |
| Unique strings (XML + `elemental.str`, deduplicated) | 11,114 |
| Occurrences | 15,712 |
| Source characters | 433,195 |

`<Translate>` lists mark localisable elements. `FileName` is deliberately
excluded: in `CoreLayeredMusic.xml` it names music assets, so translating it
would break playback. Three vanilla XML files have mismatched tags; the
extractor is regex-based and handles them.

## Requirements

- Python 3.11+
- The game install (read-only)
- OpenCC (`opencc-python-reimplemented`) for `make translate`
- fontTools **only** for regenerating fonts (`make fonts`); the generated
  subsets are committed under `assets/fonts/`

## Commands

```bash
# Re-extract strings after a game update (writes source.jsonl + layout.json)
make source GAME_DIR="/path/to/FE Legendary Heroes"

# Machine-translate pending units (resumable; OpenCC s2twp post-pass)
make translate TRANSLATE_PYTHON=.venv-font/bin/python

# Canonical build: apply translations, write fonts/INI, make the zip
make build GAME_DIR="/path/to/FE Legendary Heroes"

# Regenerate the committed CJK subsets after adding new characters
make fontenv
make fonts FONT_PYTHON=.venv-font/bin/python
```

Output: `dist/fallen-enchantress-lh-tc-v0.1.2.zip`.

`make build` is the single canonical command for a release; it is deterministic
(sorted zip entries, fixed 1980 timestamps).

## Translation workflow

The project uses the repo's `translation-tool` state format:

```
translation/
├── project.json     en → zh-TW, google backend
├── source.jsonl     deduplicated source units (id = sha1 prefix)
├── state.jsonl      machine / manual / status per unit
└── glossary.tsv     manual terms (titles, resources, UI)
```

`bulk_translate.py` batches 20 strings per request, protects glossary terms,
`%s`/`%d` placeholders, `{0}` tokens, `<tags>` and newlines, validates that
every token survived in order, and checkpoints after every batch. Re-running it
skips finished units. `to_traditional.py` converts any Simplified output with
OpenCC `s2twp`.

Review with the shared CLI:

```bash
uv run tl status translation
uv run tl review translation --status translated
uv run tl export translation --out /tmp/zh-TW.json --format json
```

## Encoding

- The shipped XML is ISO-8859-1 (1,851 files) or UTF-8 (15 files). Translated
  XML is written as **CP950** with `encoding="cp950"` in the declaration.
- `elemental.str` is **CP950 (Big5)** with CRLF, not UTF-8.
- Why: the game converts narrow strings with the system ANSI code page. It
  imports `___lc_codepage_func`, and the narrow→wide facet passes the locale
  code page to `MultiByteToWideChar`. The target Windows install reports ACP
  `950` and locale `0404` (zh-TW). A UTF-8 `.str` was observed in-game as
  garbled CJK/`?` boxes on 2026-12-03; the CP950 `.str` fixed the main menu.
  The XML files are parsed by pugixml, which is lenient about the byte stream;
  the UI then converts the stored narrow text through the same ACP path, so XML
  is written as CP950 too.
- `make build` uses `STR_ENCODING=cp950` and `XML_ENCODING=cp950` by default.
  For a different ANSI code page (e.g. zh-CN 936) pass `STR_ENCODING=936
  XML_ENCODING=936`; the canonical zh-TW release uses the defaults.
- The XML CP950 path is in-game verified on the main menu, 劇情模式 selection
  and new-game screen (2026-12-03). `make build XML_ENCODING=utf-8` restores the
  previous UTF-8 XML build if a future engine build requires it.
- The build prefers Vortex's `<file>.vortex_backup` sources when present, so it
  can rebuild while the previous patch is still deployed. A plain vanilla
  install works without backups.

## Fonts

Noto Sans TC (SIL OFL 1.1) is instanced at weights 400/700 and subset to the
characters used by the translation plus ASCII, Latin-1, CJK punctuation and
full-width forms. `Register.ini` keeps its original four slots and puts the two
CJK faces in slots 2 and 3 (`Noto Sans TC`, `Noto Sans TC Bold`);
`FontSwap.ini` remaps every requested face to them, so titles and body text
both render CJK. BankGothic and Trajan Pro stay registered for Latin text.

`make fonts` writes `assets/fonts/charset.txt`; `make build` refuses to package
a translation containing characters outside that set.

## Safety

- Vortex backs up replaced files as `<file>.vortex_backup`; purge restores the
  vanilla bytes.
- Purge before re-installing/updating — a stale backup blocks a re-deploy.
- Steam "verify integrity" while deployed replaces linked files; purge first.
- Enable only one translation patch at a time (all of them replace the same
  `data/English` tree).
- `data/English` is about 560 MB; keep the Vortex staging folder on the same
  volume as the game so hardlink deployment only duplicates changed files.

## Known limitations

- Machine translation without human review. Names are transliterated
  inconsistently in places; the glossary covers only high-frequency terms.
- Editor/scripting strings (`if … then … end`) are translated literally.
- Font metrics were not tuned in-game; `VOffset`/`SizePadding` may need
  adjustment after visual testing.
- The three malformed vanilla XML files are patched by regex; verify their
  in-game behaviour if a future game update changes them.
