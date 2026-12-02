# Vortex Extension — Omerta: City of Gangsters

A [Vortex](https://www.nexusmods.com/about/vortex/) game extension for
**Omerta: City of Gangsters** (Steam App ID `208520`).

> Status: `0.1.0` scaffold. The extension code and packaging are complete; it
> has not yet been exercised against a live Vortex install. See the test
> checklist in [`../docs/vortex-extension.md`](../docs/vortex-extension.md).

## Features

- Auto-discovers the game through Steam (App ID `208520`)
- Registers `OmertaSteam.exe` and requires `Local/English.hpk`
- Launches through Steam for overlay support
- **Single game-root mod type** for translation, font and data patches
- **Layout detection:** root-relative paths deploy as-is; a single wrapper
  folder is stripped automatically
- **Rejects bare `English.hpk` / `Game.csv`** and other ambiguous layouts
- Defers FOMOD archives to Vortex's built-in installer UI
- Case-insensitive path matching

## Installation

1. Build the zip with `make package` (or download it from GitHub Releases).
2. Open Vortex → **Extensions** tab.
3. Drag the ZIP onto the Extensions area (or use *Install from file*).
4. Click **Enable**, then restart Vortex.

The game appears under **Manage → Omerta: City of Gangsters**.

## Supported Mod Layout

The archive must mirror the game root:

```
omerta-tc-v1/
├── Local/English.hpk        # CurrentLanguage/Game.csv + cyrillic font
├── Packs/Fonts.hpk          # rebuilt font archive
└── Packs/CommonAssets.hpk   # optional font archive
```

→ Deployed to the game install directory, wrapper stripped.

Recognised first-level directories: `Packs`, `Local`, `Dlc`, `Lua`, `Data`,
`Shaders`, `UI`, `Movies`, `Maps`, `BinAssets`, `CommonAssets`, `Textures*`,
`Sounds`, `Music`.

The extension does **not** rebuild HPKs. Mod authors build archives with the
`hpk` tool (version 1, ZLIB chunks) and ship the finished `Local/` and `Packs/`
trees. A bare `English.hpk` at the archive root is rejected because its
destination is ambiguous.

## Traditional Chinese patch

The companion pipeline in [`../tc-localization/`](../tc-localization/README.md)
builds a zh-TW zip (`Local/English.hpk`, `Packs/Fonts.hpk`,
`Packs/CommonAssets.hpk`). Install it as a normal mod through this extension;
the generic installer recognises every path in that package.

## Building

```bash
cd omerta/vortex-ext
make check      # node --check + info.json validation
make package    # → dist/vortex-omertacityofgangsters-v0.1.0.zip
```

The zip root contains `info.json`, `index.js` and `gameart.jpg`.

## Deployment Notes

- Vortex backs up a replaced file to `<file>.vortex_backup`; purge restores it.
- A rebuilt HPK from a different game build can crash the game at startup.
  Build from the current Steam build and state that build on the mod page.
- Steam "verify integrity" overwrites a deployed HPK; purge first.
- Enable only one localization patch at a time — all of them replace
  `Local/English.hpk`.

## Source Code

<https://github.com/shc261392/crystal-mods/tree/main/omerta/vortex-ext>
