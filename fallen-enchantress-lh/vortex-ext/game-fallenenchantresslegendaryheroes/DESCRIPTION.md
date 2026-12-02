# Fallen Enchantress: Legendary Heroes · Vortex Game Support Extension

Adds mod management support for **Fallen Enchantress: Legendary Heroes**
(Steam App ID `228260`) to Vortex.

> Status: `0.1.0` — first scaffold. Detection, installers and packaging are
> implemented; the in-game test checklist in
> [`../docs/vortex-extension.md`](../docs/vortex-extension.md) has not been
> run against a live Vortex install yet.

---

## Game Detection

Vortex discovers the game through Steam (App ID `228260`) and registers
`LegendaryHeroes.exe`. Launching goes through the Steam client so the overlay
is injected.

---

## Two Deployment Roots

The game reads mods from two unrelated places, so the extension registers two
mod types.

### 1. Game root — translation and font patches

Default mod type (`queryModPath: '.'`). Files are deployed into the install
directory, for example:

```
data/English/*.xml          # translated game data
elemental.str               # translated string table
Fonts/*.ttf, Fonts/*.ini    # font replacement
FontSwap.ini                # font remapping
```

### 2. Documents Mods overlay — content mods

Mod type `fe-lh-usermod`, deployed to:

```
<Documents>\My Games\LegendaryHeroes\Mods\{Data,Gfx,Movies,Screens}
```

`<Documents>` is resolved with `util.getVortexPath('documents')`, so a
OneDrive-redirected Documents folder works. The game itself resolves the same
known folder via `SHGetFolderPathA`.

Content mods in this overlay require `EnableMods=1` under `[GameOptions]` in
`Documents\My Games\LegendaryHeroes\Prefs.ini`. **Translation and font patches
do not need this flag.**

---

## Installers

### Documents overlay installer *(priority 15)*

Recognises an archive when, after stripping one optional wrapper folder, every
top-level folder is one of `Data`, `Gfx`, `Movies`, `Screens` **and** there is
no `data/English` tree. Emits `setmodtype` so the files deploy into the
Documents overlay.

This heuristic is deliberately conservative. The game root also has `Gfx/`,
`Movies/` and `screens/`, so an archive that patches only those game-root
folders is currently treated as overlay content. If real mods turn out to use
per-mod subfolders (`Mods/<Name>/Data/…`), the mapping will be adjusted after
inspecting actual archives.

### Game-root installer *(priority 20)*

Accepts archives that contain a recognisable game-root path:

- `data/…` (case-insensitive)
- `Fonts/…`
- `FontSwap.ini` or `elemental.str` at the archive root

**Two archive layouts are supported automatically:**

| Layout | Example | Result |
|--------|---------|--------|
| Root-relative | `data/English/foo.xml` | Deployed as-is |
| Wrapper folder | `my-tc-v1/data/English/foo.xml` | Wrapper stripped |

Archives with no recognisable game-root path are **rejected** with an error, so
nothing is silently deployed into a random subfolder. FOMOD archives are
declined so Vortex can show its built-in installer UI.

---

## Deployment Safety

Vortex's linking deployment backs up a replaced file to `<file>.vortex_backup`
before linking, and purge restores the original. Consequences:

- Purge returns `data/English` and `elemental.str` to vanilla bytes.
- A stale `.vortex_backup` blocks a second deploy; purge before re-installing a
  translation patch.
- Steam "verify integrity of game files" while a patch is deployed replaces the
  linked files and breaks the deployment. Purge in Vortex, verify, redeploy.
- `data/English` is about 560 MB. Hardlink deployment only duplicates changed
  files; copy deployment duplicates the tree per profile. Keep the staging
  folder on the same volume as the game for hardlinks.

---

## Conflicts

- Two translation patches target the same `data/English/*.xml` and
  `elemental.str`; enable only one at a time.
- Ship fonts inside the translation package so `Fonts/Register.ini` and
  `FontSwap.ini` do not conflict between two mods.
- Content mods (`fe-lh-usermod`) and translation patches can coexist.

---

## Source Code

<https://github.com/shc261392/crystal-mods/tree/main/fallen-enchantress-lh/vortex-ext>
