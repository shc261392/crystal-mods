# Fallen Enchantress: Legendary Heroes — modding & zh-TW localization research

Status: research notes, 2026-12-02. The "Verified" statements were read
directly from the local Steam install
(`D:\SteamLibrary\steamapps\common\FE Legendary Heroes`, a.k.a.
`/mnt/d/SteamLibrary/steamapps/common/FE Legendary Heroes`) and from the user
data folder. Anything marked **Hypothesis** still needs an in-game test; do not
build a release on a hypothesis.

## 1. Identity and install

| Field | Value | Evidence |
| --- | --- | --- |
| Steam App ID | `228260` | `steamapps/appmanifest_228260.acf` |
| Steam build | `9573013` | same manifest |
| Install size | ~4.1 GiB (manifest: 4,360,487,473 B) | `du` / manifest |
| Main exe | `LegendaryHeroes.exe` | install dir |
| Engine | Kumquat (Stardock in-house) | PCGW; exe strings `kumquat3d\source\...` |
| Renderer | Direct3D 9 | exe strings: `CD3D9Renderer`, `D3D9RendererUtility` |
| Localized data | English only in this depot | `appmanifest` language block; `data/English` only |
| Proton | Silver, 30 reports (best platinum) | ProtonDB summary API, 2026-12-02 |

The game is a standalone expansion of *Fallen Enchantress* (2012). Several
strings and the readme still refer to the base game (`FallenEnchantress`,
`Elemental`), but the shipped data root is the Legendary Heroes one.

## 2. Data layout (verified)

```
FE Legendary Heroes/
├── LegendaryHeroes.exe
├── Settings.ini              # shipped defaults (EnableMods=0, UseLocalizedData=1)
├── FontSwap.ini              # per-face font overrides
├── Fonts/
│   ├── Register.ini          # 4 registered faces
│   ├── BankGthd.ttf
│   ├── TrajanPro-Bold.otf
│   ├── TEMPSITC.TTF
│   ├── seguisb.ttf
│   ├── segoeui.ttf           # present, not registered
│   └── Bo Chen Font.ttf      # present, not registered (no CJK coverage)
├── SDNXLFonts.dll            # DirectWrite text backend
├── SDNXL/                    # UI layouts (MainMenu.xml, ModsUI.xml, ...)
└── data/
    ├── Default.ini
    ├── Data.zip              # save-game temp container, NOT game data
    ├── ExtraFactionData.xml
    ├── MultiplayerColors.xml
    ├── Animations/ CutScenes/ Maps/
    └── English/              # <- the live data + text root, 560 MB
        ├── elemental.str     # UI string table
        ├── *.xml             # unit/ability/spell/quest/… definitions
        └── Core Tiles/ Core Stamps/ Core World/ Scenarios/ …
```

Numbers measured on the installed build:

- `data/English`: 78 top-level entries, **1,866 XML files** in a 560 MB tree,
  **1,825** of them declare a `<Translate>` element.
- `data/elemental.str`: 181,819 B, 5,849 lines, **4,377 bracketed lines**
  (including `[TABLEALIAS …]` declarations), CRLF, no BOM, Latin-1 with only
  6 non-ASCII bytes.
- XML declarations (only files that declare one): 572 × `ISO-8859-1`,
  72 × `iso-8859-1`, 11 × `utf-8` — case and quoting vary.
- `data/Data.zip` is a save container (`Save.tmp`, `Description.txt`,
  `TimeInGame.txt`, `Misc.txt`), **not** packed game data — do not try to read
  game XML out of it.

## 3. Where the text lives

### 3.1 `elemental.str` (UI strings)

An INI-like table with aliases:

```
[TABLEALIAS SaveGames]

[AutoSave] AutoSave
[MapSize] Map size:
[TimeInGame] Time Played:
```

- Keys are bracketed and must never be translated; only the value after `]`.
- Placeholders `%s`, `%d`, `%i` appear in values and must be preserved.
- CRLF line endings, no BOM, Latin-1 in the vanilla file.
- **Runtime encoding is the system ANSI code page, not UTF-8.** The exe imports
  `___lc_codepage_func` and its narrow-string conversion facet passes the locale
  code page to `MultiByteToWideChar`. On the target zh-TW Windows (ACP `950`),
  the translated `.str` must be **CP950 (Big5)**. A UTF-8 `.str` was observed
  in-game as garbled CJK/`?` boxes on 2026-12-03.
- String tables are looked up by alias + key, so adding/removing keys is risky;
  the safe edit is value-only.

### 3.2 `data/English/*.xml` (game data text)

Text is stored inline in XML properties, not via `.str` keys:

```xml
<DataChecksum NoParse="1">
    <Ignore>DispName</Ignore>
    <Translate>DisplayName,Description</Translate>
</DataChecksum>
<AbilityBonusOption InternalName="Abjuration">
    <DisplayName>Abjuration</DisplayName>
    <Description>Allows the unit to cast Protection from Cold and Protection from Fire spells</Description>
```

- `<Translate>` lists the fields the game considers localizable; `<Ignore>`
  lists technical fields.
- No `<DisplayName>[` key reference was found in any XML file (0 matches across
  the tree), so translation means editing the element text in place.
- The exe contains a `*.xml` glob, so the data root is scanned for XML files
  rather than driven by a hard-coded file list. That is also why stray files in
  `data/English` (e.g. `foo.xml.vortex_backup`) are worth checking on first
  launch.
- Files mix encodings: rewrite each file in the encoding it already declares
  (or convert the declaration and the bytes together), and keep the CRLF line
  endings. Never "normalise" 1,866 files to UTF-8 blindly — the engine honours
  the declared encoding, and line endings/byte changes are easy to get wrong.

### 3.3 Consequences for a zh-TW patch

1. UI text (`elemental.str`) and data text (XML) are two separate pipelines.
2. There is no `data/Chinese` / locale switch to add: the engine reads
   `data/English`, and the depot installs English only. A zh-TW patch therefore
   **replaces the English data**. Community Chinese patches for this game are
   distributed as whole-folder replacements (reported third-party packages, not
   downloaded or inspected here), which is consistent with this finding.
3. Because data files double as gameplay definitions (abilities, units,
   quests), a translation patch must be re-based on every game update. Record
   the build ID it was made against.

## 4. How the game finds localised data

Verified:

- `Settings.ini` and `Prefs.ini` both carry `[GameOptions] UseLocalizedData=1`
  and `EnableMods=0`.
- The exe string table contains a `Language` component next to `Data\`; that
  is what selects the `English` data folder. The Steam depot contains only
  `English`, so there is no evidence of a runtime language picker or of
  additional locale folders.
- `LegendaryHeroes.exe` imports `SHGetFolderPathA` and builds its user path
  from `My Games`; the live user folder on this machine is
  `C:\Users\shado\OneDrive\Documents\My Games\LegendaryHeroes` (OneDrive
  redirect — **do not hard-code `%USERPROFILE%\Documents`** in any installer).

**Hypothesis (not tested):** renaming `data/English` to another name and
pointing `Language` at it would work, but nothing in the install suggests the
game accepts an arbitrary locale name, and there is no shipped second locale to
copy the mechanism from. Do not design around this.

## 5. Fonts and Traditional Chinese

Verified files and behaviour:

- `Fonts/Register.ini` registers exactly four faces:

  | Slot | FaceName | FileName |
  | --- | --- | --- |
  | Font0 | BankGothic Md BT | BankGthd.ttf |
  | Font1 | Trajan Pro | TrajanPro-Bold.otf |
  | Font2 | Tempus Sans ITC | TEMPSITC.TTF |
  | Font3 | Segoe UI SemiBold | seguisb.ttf |

- `FontSwap.ini` remaps engine-requested faces (Arial, Trajan Pro, Tahoma,
  Times New Roman, BankGothic Md BT, Verdana — weights 400/700) to a `Face=`
  family, with optional `VOffset`, `VOffsetCent`, `SizePadding`,
  `HeightPercentIncrement`, `SmallHeight`, `Weight`, `WeightNoDWrite`,
  `Special`, `ForcePink` and `ShowNames`.
- The shipped `FontSwap.ini` already remaps `Tahoma Weight 700` to
  `Segoe UI SemiBold` (weight 400), and that face is registered — strong
  evidence the override file is live, though not traced in code.
- `SDNXLFonts.dll` (+ `.pdb`) is the text renderer; its strings include
  `DirectWrite`, `UTF-8` and `UTF-16LE`, so glyph rendering is not limited to
  Latin-1.
- `Fonts/Bo Chen Font.ttf` and `Fonts/segoeui.ttf` are present but neither
  registered nor referenced. `fc-scan` reports no Chinese/Japanese/Korean
  language coverage for Bo Chen Font, so it is not a usable CJK fallback; no
  shipped font in this install covers zh-TW.

Proposed zh-TW font path (needs in-game verification):

1. Ship a Traditional-Chinese-capable TTF/OTF with an OFL licence
   (e.g. Noto Sans TC / Source Han Sans TC) into `Fonts/`.
2. Add it to `Fonts/Register.ini` as a new `Font4` (`FaceName` = the font's
   real family name, `FileName` = the shipped file).
3. In `FontSwap.ini`, map every face the UI actually requests (start with
   Arial / Tahoma / Trajan Pro / Verdana, both weights) to that family, and
   tune `VOffset`, `SizePadding` and `SmallHeight` because CJK glyphs are
   taller and wider than the Latin originals.
4. Test menus, tooltips, city/unit panels, combat floaters, quest log and the
   main menu — the game uses several faces and sizes, and a missing mapping
   falls back to the original face (tofu boxes for CJK).

**Hypothesis:** `Register.ini` + `FontSwap.ini` alone are sufficient and no DLL
patch is needed, because the renderer already supports UTF-8/UTF-16. Verify
before claiming a font patch works; if DirectWrite ignores the override, the
fallback is a DirectWrite-level font substitution or a different renderer path.

Note: glyph coverage matters — zh-TW needs characters that zh-CN fonts often
omit or draw with mainland forms (e.g. 裏, 著, 於, 為). Use a TC-first font,
not a SC font with a TC fallback.

## 6. Mod support (verified on disk, semantics partly community-reported)

- Mods are gated by `EnableMods` (`[GameOptions]`, in the live
  `Prefs.ini` under `Documents\My Games\LegendaryHeroes\`).
- The user folder is auto-created with:
  `Effects/ Items/ Maps/ Mods/ Quests/ Race/ RaceTypes/ Saves/ Stamps/ Tiles/ Units/`
  plus `Prefs.ini` and `debug.err`.
- `Mods/` itself is pre-created with `Data/ Gfx/ Movies/ Screens/` — i.e. it
  mirrors the game root. Exe strings confirm lookups such as
  `%s\Mods\Data\Maps\TacticalMaps\%s.xml` and `%s\Mods\Data\Maps\%s.xml`, and
  a `\Mods` search root next to `\Data`.
- `SDNXL/ModsUI.xml` and `SDNXL/DownloadMod.xml` show the game has an in-game
  mod UI, but no mod manager beyond the on/off switch was verified.
- **Community-reported, not reproduced here:** mods that override an existing
  base object behave inconsistently by object type (some preserve the base
  record's untouched fields, some replace the whole record). For a full text
  patch this is exactly the failure mode that can silently strip gameplay
  data.

Design consequence: **do not implement the zh-TW patch as a `Mods/` overlay.**
Replace `data/English` files. Use the `Mods/` overlay only for content mods
(new maps, new units) where adding files is the point.

## 7. Translation pipeline (implemented)

The pipeline lives in [`../tc-localization/`](../tc-localization/README.md):

1. `scripts/extract.py` reads the installed build read-only, extracts the
   `<Translate>` fields (excluding `FileName`, which names music assets) and
   `elemental.str` key/value pairs, and writes `source.jsonl` plus a
   `layout.json` with per-file SHA-256 hashes and element ordinals.
2. `bulk_translate.py` translates with a glossary, protecting `%s`/`%d`,
   `{0}`, `<tags>` and newlines; `to_traditional.py` applies OpenCC `s2twp`.
3. `scripts/apply.py` verifies each source hash, replaces only the matched text
   spans, rewrites both XML and `elemental.str` as CP950 (the system ACP; XML
   declaration changed to `cp950`), and checks the tag sequence and placeholder
   tokens afterwards. It prefers Vortex's `.vortex_backup` files when present,
   so it can rebuild while a previous patch is deployed.
4. `scripts/build_font_assets.py` writes the Noto Sans TC subsets,
   `Fonts/Register.ini` and `FontSwap.ini`.
5. `make build` produces a deterministic Vortex zip that mirrors the game root.

The engine uses pugixml (`pug::xml_parser`). XML bytes are parsed leniently and
the UI then converts narrow text through the C locale:
`LegendaryHeroes.exe` imports `___lc_codepage_func`, and the narrow→wide facet
passes the locale code page to `MultiByteToWideChar`. The target Windows reports
ACP `950` / locale `0404` (zh-TW). The CP950 `.str` fixed the main menu
(2026-12-03); the scenario/new-game XML screens were still garbled with UTF-8
XML, so v0.1.2 writes XML as CP950 as well. That build is confirmed in-game for
the main menu, 劇情模式 selection and the new-game screen. The exe's separate UTF-8 helper
(`MultiByteToWideChar(CP_UTF8, …)`, code page `0xFDE9`) covers other data, not
this UI text path.

The declared XML encoding is set to `cp950`. Pugixml ignores the declaration's
encoding (it only auto-detects a BOM), so the text bytes pass through unchanged;
this keeps the file self-consistent for editors. If a future engine build makes
pugixml strict, use `XML_ENCODING=utf-8` and revisit the UI conversion.

In-game checks from the original plan remain the release gate: new game,
existing save, all UI screens, tooltips, combat log, quest text, and a
font-fallback pass.

## 8. Open questions

- Does the engine reject unknown files inside `data/English` (e.g. Vortex's
  `file.xml.vortex_backup`)? The exe has a `*.xml` glob, so `.vortex_backup`
  should not match it, but confirm no startup scan error.
- Does the game checksum `data/English` (`DataChecksum` nodes exist *inside*
  XML) in a way that a text edit invalidates? Community patches work, so
  probably not, but confirm with a one-line edit before a full translation.
- Does `FontSwap.ini` accept an arbitrary family name for every UI face, or
  only the families listed? Test one face at a time.
- Are `.str` table aliases used by save games? Changing values is safe; adding
  or removing keys is not.
