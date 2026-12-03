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
data/English/**.xml          translated XML, CP950
data/English/elemental.str   translated string table, CP950 + CRLF
SDNXL/**.xml                 translated UI overlays (menus, dialogs), CP950
Fonts/NotoSerifTC-*.ttf      OFL Noto Serif TC subsets (book/lore)
Fonts/NotoSansTC-*.ttf       OFL Noto Sans TC subsets (UI)
Fonts/Register.ini           registers the four CJK faces
Fonts/NotoSansTC-OFL.txt     font licence
FontSwap.ini                 serif for book/lore, sans for UI
```

The game install is **never modified** by the build. Vortex performs the
deployment and keeps `.vortex_backup` copies of replaced files.

## Extracted volume

| Item | Count |
| --- | ---: |
| XML files scanned | 1,866 |
| XML files with translatable elements | 1,814 |
| Unique strings (XML + `.str` + SDNXL UI, deduplicated) | 15,515 |
| Occurrences | 23,457 |
| Source characters | 1,026,353 |

`<Translate>` lists mark localisable elements. Because 41 vanilla files have no
`<Translate>` block (notably `CoreUnits.xml`), a curated display-field fallback
also covers `DisplayName`, `UnitDisplayName`, `Description`, `Backstory`,
`LorebookIntroText`, `Provides`, `Text`, `BodyText`, `LogText`,
`ConversationText`, `ChoiceText`, `AnswerText`, header/tutorial text and
similar leaf fields. `FileName` is deliberately excluded (music asset names). Three vanilla
XML files have mismatched tags; the extractor is regex-based and handles them.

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

Output: `dist/fallen-enchantress-lh-tc-v0.1.7.zip`.

```bash
# Export proofreading tables
make review
#   review/glossary-review.tsv  names/titles/UI terms (~900 rows)
#   review/review-all.tsv       every source/target pair (14,489 rows)
```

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

The patch uses a hybrid pair, both SIL OFL 1.1 and subset to the translated
characters plus ASCII, Latin-1, CJK punctuation and full-width forms:

- **Noto Serif TC** (slots 0/1) for book/lore text and the serif display faces.
- **Noto Sans TC** (slots 2/3) for menus, tooltips, buttons and body UI.

`FontSwap.ini` maps Trajan Pro, Times New Roman and BankGothic to the serif
faces, and Tahoma, Arial, Verdana, Tempus Sans and Segoe UI to the sans faces.
`Register.ini` keeps four slots; the original Latin faces are no longer
registered.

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
  inconsistently in places; `make review` exports the name/term table and the
  full source/target list for proofreading.
- A few labels are **hardcoded in `LegendaryHeroes.exe`** and cannot be
  translated by data files: `Race`, `Traits`, and possibly other built-in
  labels. Removing them requires binary patching, which is out of scope here.
- Logo/title art (e.g. `FALLEN ENCHANTRESS`) is an image, not text.
- Editor/scripting strings (`if … then … end`) are translated literally.
- Font metrics were not tuned in-game; `VOffset`/`SizePadding` may need
  adjustment after visual testing.
- The three malformed vanilla XML files are patched by regex; verify their
  in-game behaviour if a future game update changes them.
