# Omerta: City of Gangsters — modding & zh-TW localization research

Status: research notes, 2026-12-02. "Verified" means read directly from the
local Steam install (`D:\SteamLibrary\steamapps\common\Omerta`, a.k.a.
`/mnt/d/SteamLibrary/steamapps/common/Omerta`) or produced by a tool run
against it. "Hypothesis" means it still needs an in-game test.

## 1. Identity and install

| Field | Value | Evidence |
| --- | --- | --- |
| Steam App ID | `208520` | `steamapps/appmanifest_208520.acf` |
| Steam build | `157403` | same manifest |
| Install size | 1.43 GB (manifest: 1,425,919,441 B) | manifest / `du` |
| Main exe | `OmertaSteam.exe` | install dir |
| Engine | Sol (Haemimont in-house) | PCGW; exe strings |
| Renderer | Direct3D 9 | exe: `Direct3DCreate9`, `d3d9.dll`, `RenderDevice::Init()` |
| Steam depot language | english only | `appmanifest` `InstalledDepots.language` |
| Proton | Gold, 12 reports (best platinum) | ProtonDB summary API, 2026-12-02 |

Layout:

```
Omerta/
├── OmertaSteam.exe
├── AppData.exe / AppData.exe.config        # launcher helper
├── KalypsoLauncher.dll
├── Local/
│   ├── English.hpk                          # 405,279 B — all UI/game text
│   └── Voices/English.hpk                   # 57,929,416 B — voice lines
├── Packs/
│   ├── Data.hpk  UI.hpk  Lua.hpk  Fonts.hpk
│   ├── CommonAssets.hpk  BinAssets.hpk  Shaders.hpk
│   ├── Textures*.hpk  Sounds.hpk  Music.hpk  Comic.hpk
│   └── LoadingScreens.hpk  TextureLists.hpk
├── Dlc/
│   ├── dlc1.hpk dlc2.hpk dlc3.hpk expansion.hpk specialEdition.hpk
└── Movies/ DirectXRedist/
```

No `Documents\My Games\Omerta` folder exists yet on this machine (the game has
not been run), so user-data paths are **not verified**. Nothing in the text
pipeline needs them.

## 2. The HPK container (verified)

`Local/English.hpk` starts with magic `BPUL` (not `HPK`) and a version field
`1`, followed by per-file ZLIB chunks (32,768 inflated bytes per chunk) and a
directory/filesystem table at the end of the file (`hpk debug-print` shows
`filesystem entries: 5` for this two-file archive). This is the Haemimont
"Sol" archive used by Tropico 3–5, Omerta, Victor Vran and Surviving Mars.

`hpk` (nickelc/hpk, Rust; v0.3.12 used here) lists, extracts and creates these
archives:

```bash
hpk list    Local/English.hpk
hpk extract Local/English.hpk out/
hpk create  out/ Local/English.hpk
```

Verified for Omerta:

- `hpk debug-print Local/English.hpk` reports `filesystem entries: 5`,
  `fonts/gnuolane_free_cyrillic.ttf` and `CurrentLanguage/Game.csv`, both ZLIB
  chunked at 32,768 bytes.
- A full round-trip (`extract` → `create`) produced a valid 436,939-byte
  archive with the same two files and the same ZLIB chunking. The byte size
  differs from the original (405,279 B) because the compressor/layout differs;
  that is expected.
- **Do not** use `--cripple-lua-files` (that flag is for Victor Vran /
  Surviving Mars). `--filedate-fmt short` is the documented Omerta-compatible
  file-date format when `--with-filedates` is used; the shipped archives do not
  contain a `_filedates` member, so the default `create` invocation is the one
  to start from.
- `hpk create` compresses `lst,lua,xml,tga,dds,xtex,bin,csv` by default, which
  covers `Game.csv` and all Lua. Keep that default when rebuilding `Local` or
  `Packs` archives.

Still to verify in-game: whether the engine accepts an HPK whose member order
and zlib stream differ from the retail archive. The format is content-addressed
by path, not by hash, so it should — but test before publishing.

## 3. Localization: `Local/English.hpk`

Verified archive contents:

```
CurrentLanguage/Game.csv                 # 2,666,793 B inflated
Fonts/gnuolane_free_cyrillic.ttf         # 60,448 B inflated
```

The exe contains the strings `Local/`, `.hpk`, `CurrentLanguage` and
`CurrentLanguage/Voices`. Inference from those strings: the engine builds
`Local/<Language>.hpk` and maps the archive's members under the virtual root
`CurrentLanguage/`. With an English-only depot, `English.hpk` is the file to
replace. Replacing the whole file also keeps the font member in sync.

### 3.1 `Game.csv` shape (verified)

- 9,097 CSV records including the header → **9,096 translatable strings**.
- Exactly 12 columns in every record:
  `ID,Revision,Text,Location,Context,Actor,Voice Actor,Old Revision,Old Text,Old Translation,New Translation,Status`.
- Valid UTF-8 (1,566 non-ASCII bytes, all decodable), no BOM.
- 14,394 physical lines: `Text` fields may be quoted and contain embedded
  newlines, so a naive line-based parser breaks. Python's `csv` module reads
  every row as 12 columns — use a real CSV parser, not `split(',')`.
- **Mixed line endings:** 4,095 CRLF sequences and 14,394 LFs. Records are not
  uniform, so do not re-serialise the whole file; replace only the `Text`
  field bytes per record and leave everything else untouched.
- `Text` carries engine markup: 427 distinct `<…>` tokens, including
  `<who>`, `<number>`, `<color>`/`</color>`, `<font>`/`</font>`,
  `<italic>`, `$<price>`, and one `%s1` format string. Tags, placeholders and
  embedded newlines must survive translation byte-for-byte.
- `Location` points at the originating Lua file and line (e.g.
  `CommonLua/Classes/Sequences/Sequence.lua(00007)`), useful for context.
- The last four columns (`Old Text`, `Old Translation`, `New Translation`,
  `Status`) are translation-tool metadata from the community Paratranz project,
  not runtime fields. **Only edit `Text`** and leave every other column byte
  identical; the engine's parser behaviour for extra columns is not documented.

### 3.2 zh-TW notes

- Convert to Traditional Chinese with Taiwan vocabulary (e.g. 警察局, 幫派,
  現金), not a mechanical SC→TC conversion.
- Do not translate `ID`, `Location`, `Context`, `Actor`, `Voice Actor`.
- Keep `"` quoting and embedded newlines exactly as shipped (mixed CRLF/LF —
  see above). After export, a diff must show only changed `Text` values: same
  record count, same 12 columns, no re-quoting, no reordering.
- UTF-8 is confirmed valid for the shipped file. Whether the engine's parser
  accepts a UTF-8 BOM or non-UTF-8 code pages is untested — ship UTF-8 without
  BOM and verify one string with CJK glyphs early.

### 3.3 Alternative (smaller download, more risk)

Ship only `CurrentLanguage/Game.csv` inside a rebuilt `English.hpk`. That drops
the bundled cyrillic font member from the archive; if the engine expects it for
the font fallback chain, keep it. Rebuilding the full archive (`extract` →
translate → `create`) is the safer default.

## 4. Fonts for Traditional Chinese

Verified:

- `Packs/Fonts.hpk` contains 6 files:
  `gnuolane rg.ttf`, `gnuolane bd.ttf`, `gnuolane rg it.ttf`,
  `gnuolane bd it.ttf`, `gnuolane_free_cyrillic.ttf`, `NanumGothic.ttf`
  (2,636,177 B archive).
- `Packs/CommonAssets.hpk` additionally ships `Fonts/DroidSans.ttf`,
  `Fonts/DroidSans-Bold.ttf`, `Fonts/gnuolane_free_cyrillic.ttf`.
- `Packs/Lua.hpk` contains `Lua/FontStyles.lua` (Lua 5.1 bytecode) which maps
  style names to `"<family>, <size>[, bold]"`, using families `GnuolaneRg`,
  `GnuolaneBd`, `GnuolaneFreeCyrillic` and `Droid` (e.g. `Menu16` →
  `GnuolaneRg, 16`, `Droid16` → `Droid, 16`, `Menu18Cyr` →
  `GnuolaneFreeCyrillic, 18, bold`).
- `NanumGothic.ttf` (family `NanumGothic`/`나눔고딕`, Korean coverage only —
  `fc-scan` reports `ko`, no `zh`) ships in `Fonts.hpk` but no Lua style in
  `Lua.hpk` references it and the exe does not name it. So its presence alone
  does not prove a CJK family can be selected via `FontStyles`.
- Name tables of the shipped fonts (verified with `fc-scan`):
  `gnuolane rg.ttf` → family `Gnuolane, Gnuolane Rg`, full name
  `GnuolaneRg-Regular`; `gnuolane bd.ttf` → `GnuolaneRg-Bold`;
  `gnuolane rg it.ttf` → `GnuolaneRg-Italic`; `gnuolane bd it.ttf` →
  `GnuolaneRg-BoldItalic`; `DroidSans.ttf` → family `Droid Sans`.
  The exe contains the exact string `@GnuolaneRg-Regular`, which suggests the
  engine references the font by its **full name**, not by the HPK member name.

**Working hypothesis:** replacing the font files plus rewriting their name
tables to the original full names (`GnuolaneRg-Regular`, `GnuolaneRg-Bold`, …)
is enough, and no Lua edit is needed. That matches the exe's
`@GnuolaneRg-Regular` reference. If the engine instead resolves by HPK member
name, no name-table rewrite is needed. Both variants are cheap to test with one
string.

Two candidate implementations, in order of risk:

1. **Font-file replacement (low risk, no code change).** Rebuild
   `Packs/Fonts.hpk` with a TC font (Noto Sans TC / Source Han Sans TC, OFL)
   saved as `gnuolane rg.ttf` / `gnuolane bd.ttf`, and use `fonttools` to set
   the name-table family/full names to `Gnuolane Rg` / `GnuolaneRg-Regular`
   and `GnuolaneRg-Bold` (Noto and Source Han are OFL 1.1 with no Reserved
   Font Name, so renaming is permitted; keep the licence file). Keep the italic
   and cyrillic members. Verify all menus, tooltips, subtitles and floating
   damage numbers.
2. **`FontStyles.lua` rewrite (higher risk).** Recompile `FontStyles.lua` with
   Lua 5.1 (`luac5.1`, matching the `\x1bLuaQ` bytecode header) so the styles
   point at a new family, add the font file to `Fonts.hpk` under its real file
   name, and rebuild `Lua.hpk`. This also lets you enlarge sizes/line spacing
   for CJK. Requires matching the engine's Lua 5.1 bytecode exactly and
   re-testing every screen.

A hybrid: ship the font under the original member names *and* (only if needed)
patch `FontStyles.lua` to a new family with adjusted sizes.

Licensing: bundle only fonts that permit redistribution (Noto/Source Han are
OFL 1.1); keep the licence file in the mod zip.

## 5. Other modding surfaces

- **Loose Lua.** The exe embeds the search path
  `.\?.lua;!\lua\?.lua;!\lua\?\init.lua;!\?.lua;!\?\init.lua`. The `.\?.lua`
  entry means a `.lua` file in the working directory can be picked up before
  the archive copies; `!` is an engine-specific prefix, most likely the mounted
  archive roots. This is a potential code-modding surface, but `Lua.hpk` ships
  **Lua 5.1 bytecode**, not source (220 `Lua/*.lua` + 362 `CommonLua/*` members
  in `Lua.hpk`), so a source file dropped loose may or may not be accepted by
  the loader. Untested.
- **Data.** `Packs/Data.hpk` holds `Data/**/*.lua` definitions (collections,
  attach presets, action FX). Same bytecode caveat.
- **DLC.** `Dlc/*.hpk` contain no `CurrentLanguage` member (checked all five),
  so the base `Local/English.hpk` covers DLC text as well.
- No official mod loader, no Steam Workshop, no mod manifest format was found.

## 6. Translation pipeline (implemented)

The pipeline lives in [`../tc-localization/`](../tc-localization/README.md):

1. `scripts/extract.py` runs `hpk extract` on the installed build read-only,
   parses `CurrentLanguage/Game.csv` with a real CSV parser, deduplicates the
   `Text` column, and writes `source.jsonl` plus a `layout.json` with the CSV
   SHA-256 and row-to-unit map.
2. `bulk_translate.py` translates with a glossary, protecting `<tags>`, `%s1`
   placeholders, `{0}` tokens and newlines; `to_traditional.py` applies OpenCC
   `s2twp`.
3. `scripts/apply.py` verifies the CSV hash, changes only `Text`, rebuilds
   `Local/English.hpk` with `hpk create` (default Omerta compression list), and
   extracts it again to verify every translated row.
4. `scripts/build_font_assets.py` replaces the Gnuolane/Cyrillic/Droid members
   with renamed Noto Sans TC instances and repacks `Packs/Fonts.hpk` and
   `Packs/CommonAssets.hpk`.
5. `make build` produces a deterministic Vortex zip.

In-game checks remain the release gate: main menu, campaign mission 1,
tooltips, subtitles, combat chatter, DLC mission, save/load and the font
fallback pass.

## 7. Open questions

- Does the engine accept a rebuilt HPK with different member order/zlib
  streams? (format suggests yes; verify with a one-string test.)
- Does the engine map style families to HPK member names, or read the TTF name
  table? (Decides §4 option 1 vs 2.)
- Does the CSV parser accept UTF-8 CJK without a codepage switch? (Ship a
  one-line test before translating 9k strings.)
- Are `Local/*.hpk` files scanned in name order, and what happens with two
  language archives present? Community packages replace the `Local` folder
  (reported, not inspected here), so multiple archives were not the tested
  configuration.
