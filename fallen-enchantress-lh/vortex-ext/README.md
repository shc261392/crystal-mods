# Vortex Extension — Fallen Enchantress: Legendary Heroes

A [Vortex](https://www.nexusmods.com/about/vortex/) game extension for
**Fallen Enchantress: Legendary Heroes** (Steam App ID `228260`).

> Status: `0.1.0` scaffold. The extension code and packaging are complete; it
> has not yet been exercised against a live Vortex install. See the test
> checklist in [`../docs/vortex-extension.md`](../docs/vortex-extension.md).

## Features

- Auto-discovers the game through Steam (App ID `228260`)
- Registers `LegendaryHeroes.exe` and launches through Steam for overlay support
- **Two mod types:**
  - game root — translation and font replacement (`data/`, `Fonts/`,
    `FontSwap.ini`, `elemental.str`)
  - Documents overlay — content mods under
    `<Documents>\My Games\LegendaryHeroes\Mods`
- **Layout detection:** root-relative paths deploy as-is; a single wrapper
  folder is stripped automatically
- **Rejects unknown layouts** instead of deploying into a random subfolder
- Defers FOMOD archives to Vortex's built-in installer UI
- Case-insensitive path matching (`data/`, `Data/`, `DATA/`)

## Installation

1. Build the zip with `make package` (or download it from GitHub Releases).
2. Open Vortex → **Extensions** tab.
3. Drag the ZIP onto the Extensions area (or use *Install from file*).
4. Click **Enable**, then restart Vortex.

The game appears under **Manage → Fallen Enchantress: Legendary Heroes**.

## Supported Mod Types

### Translation / font patch → game root

```
my-tc-v1/
├── data/English/*.xml
├── elemental.str
├── Fonts/…
└── FontSwap.ini
```

→ Deployed to the game install directory, wrapper stripped.

Recognised game-root paths: `data/`, `Fonts/`, and the root files
`FontSwap.ini` / `elemental.str`.

### Content mod → Documents overlay

```
my-content-mod/
├── Data/…
├── Gfx/…
└── Screens/…
```

→ Deployed to `<Documents>\My Games\LegendaryHeroes\Mods\`.

Requires `EnableMods=1` under `[GameOptions]` in
`Documents\My Games\LegendaryHeroes\Prefs.ini`. Translation and font patches do
**not** need this flag.

The overlay heuristic is conservative: every top-level folder must be one of
`Data`, `Gfx`, `Movies`, `Screens` and the archive must not contain
`data/English`. Because the game root also has `Gfx/` and `Movies/`, a game-root
patch that only touches those folders is currently classified as overlay
content. Adjust the mapping after inspecting real community archives.

## Traditional Chinese patch

The companion pipeline in [`../tc-localization/`](../tc-localization/README.md)
builds a zh-TW replacement zip (`data/English`, `Fonts/`, `FontSwap.ini`).
Install it as a normal mod through this extension; the game-root installer
recognises every path in that package.

## Building

```bash
cd fallen-enchantress-lh/vortex-ext
make check      # node --check + info.json validation
make package    # → dist/vortex-fallenenchantresslegendaryheroes-v0.1.0.zip
```

The zip root contains `info.json`, `index.js` and `gameart.jpg`.

## Deployment Notes

- Vortex backs up a replaced file to `<file>.vortex_backup`; purge restores it.
- Purge before re-installing a translation patch — a stale backup blocks deploy.
- Steam "verify integrity" breaks a deployed patch; purge first.
- Keep the staging folder on the same volume as the game for hardlink
  deployment (`data/English` is about 560 MB).

## Source Code

<https://github.com/shc261392/crystal-mods/tree/main/fallen-enchantress-lh/vortex-ext>
