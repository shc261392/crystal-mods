# Omerta: City of Gangsters · Vortex Game Support Extension

Adds mod management support for **Omerta: City of Gangsters**
(Steam App ID `208520`) to Vortex.

> Status: `0.1.0` — first scaffold. Detection, installer and packaging are
> implemented; the in-game test checklist in
> [`../docs/vortex-extension.md`](../docs/vortex-extension.md) has not been run
> against a live Vortex install yet.

---

## Game Detection

Vortex discovers the game through Steam (App ID `208520`) and registers
`OmertaSteam.exe`. `Local/English.hpk` is required as well, which distinguishes
a complete install from a partial depot. Launching goes through the Steam
client so the overlay is injected.

---

## Single Deployment Root

Everything text, font and data related lives under the game root, so one mod
type (`queryModPath: '.'`, `mergeMods: true`) is enough:

```
Local/English.hpk          # CurrentLanguage/Game.csv + cyrillic font
Packs/Fonts.hpk            # font members
Packs/CommonAssets.hpk     # DroidSans + cyrillic font members
Packs/Lua.hpk              # FontStyles.lua (only if repacking)
Dlc/*.hpk                  # untouched by text patches
```

No user-data mod folder has been verified for this game, so no second mod type
is registered.

The extension only **deploys** files. It never rebuilds HPKs: mod authors ship
archives built with the `hpk` tool (ZLIB chunks, version 1), which keeps the
versioned mod zip as the tested unit.

---

## Installer

One generic installer *(priority 20)*. After stripping one optional wrapper
folder, an archive is accepted when its first path segment is one of:

`Packs`, `Local`, `Dlc`, `Lua`, `Data`, `Shaders`, `UI`, `Movies`, `Maps`,
`BinAssets`, `CommonAssets`, `Textures*`, `Sounds`, `Music`.

**Two archive layouts are supported automatically:**

| Layout | Example | Result |
|--------|---------|--------|
| Root-relative | `Local/English.hpk` | Deployed as-is |
| Wrapper folder | `omerta-tc-v1/Local/English.hpk` | Wrapper stripped |

Bare `English.hpk` or `Game.csv` archives are **rejected** with a clear error:
without their `Local/` or `Packs/` parent the destination is ambiguous. The
supported format is a `Local/` tree containing `English.hpk`, or a rebuilt
`Packs/Fonts.hpk`. FOMOD archives are declined so Vortex can show its built-in
installer UI.

---

## Deployment Safety

Vortex's linking deployment backs up a replaced file to `<file>.vortex_backup`
before linking, and purge restores the original. Consequences:

- Purge restores the retail `Local/English.hpk` and `Packs/Fonts.hpk`.
- A rebuilt HPK from a different game build can crash the game at startup.
  Build the patch from the current Steam build and state that build on the mod
  page.
- Steam "verify integrity of game files" while a mod is deployed overwrites the
  linked HPK and breaks the deployment. Purge first.
- HPKs are small (405 KB for `Local/English.hpk`, 2.6 MB for
  `Packs/Fonts.hpk`); hardlink deployment avoids duplicating them. Keep the
  staging folder on the same volume as the game for hardlinks.

---

## Conflicts

- Two localization patches replace the same `Local/English.hpk`; enable only
  one at a time.
- A font-only mod and a text-only mod touch different archives and can coexist.
  A font mod that also rebuilds `Local/English.hpk` conflicts with a text mod —
  ship one combined package instead.
- DLC archives are not touched by text patches. If a future DLC ships its own
  `CurrentLanguage`, the patch must be rebuilt to include it.

---

## Source Code

<https://github.com/shc261392/crystal-mods/tree/main/omerta/vortex-ext>
