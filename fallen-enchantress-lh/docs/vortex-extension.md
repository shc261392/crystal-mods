# Vortex extension design — Fallen Enchantress: Legendary Heroes

Status: implemented in [`../vortex-ext/`](../vortex-ext/) as a v0.1.0 scaffold
(2026-12-02). The design below is the reference for that code; live-Vortex
testing is still pending (see the checklist in section 8).
The API facts below were checked against the Vortex source
(`Nexus-Mods/vortex`, `master`, December 2026) and against the working
Dawn of War extension in `dawn-of-war-de/vortex-ext/`.

## 1. Registration

| Setting | Value |
| --- | --- |
| Vortex game id | `fallenenchantresslegendaryheroes` (must match the Nexus domain) |
| Display name | Fallen Enchantress: Legendary Heroes |
| Steam App ID | `228260` |
| Executable | `LegendaryHeroes.exe` |
| Required file | `LegendaryHeroes.exe` |
| Mod path (`queryModPath`) | `'.'` (game root) |
| `mergeMods` | `true` |
| Nexus page id | `fallenenchantresslegendaryheroes` |

Discovery uses `util.GameStoreHelper.findByAppId(['228260'])`, which covers
Steam (and GOG if Galaxy registers the same path scheme; GOG is optional).

```js
context.registerGame({
  id: GAME_ID,
  name: 'Fallen Enchantress: Legendary Heroes',
  mergeMods: true,
  queryPath: () => util.GameStoreHelper.findByAppId(['228260'])
    .then((g) => g.gamePath),
  queryModPath: () => '.',
  logo: 'gameart.jpg',
  executable: () => 'LegendaryHeroes.exe',
  requiredFiles: ['LegendaryHeroes.exe'],
  requiresLauncher: (_p, store) =>
    Promise.resolve(store === 'steam' ? { launcher: 'steam' } : undefined),
  setup: (discovery) => fs.ensureDirWritableAsync(discovery.path),
  environment: { SteamAPPId: '228260' },
  details: { steamAppId: '228260', nexusPageId: GAME_ID },
});
```

`requiresLauncher` is optional but makes Vortex launch through Steam, which is
what injects the overlay; without it Vortex spawns the exe directly.

## 2. Two deployment roots, two mod types

The game reads mods from two unrelated places:

1. **Game root** — `data/English/**`, `Fonts/**`, `FontSwap.ini`. This is where
   a text/font replacement goes.
2. **Documents user mods** — `Documents\My Games\LegendaryHeroes\Mods\`
   (auto-created with `Data/ Gfx/ Movies/ Screens/`, gated by
   `EnableMods=1` in `Prefs.ini`).

Vortex installs one mod into one mod-type path, so this must be two mod types:

| Mod type | Path | Purpose |
| --- | --- | --- |
| default (`queryModPath`, no `registerModType`) | game root | data/font replacement, translation patches |
| `fe-lh-usermod` | `<documents>\My Games\LegendaryHeroes\Mods` | content mods that use the game's Mods overlay |

**Documents path:** do **not** hard-code `%USERPROFILE%\Documents`. This
machine has Documents redirected to OneDrive, and the game itself resolves the
known folder via `SHGetFolderPathA`. Use
`util.getVortexPath('documents')` (`documents` is a valid `VortexPaths` key) and
`path.join(..., 'My Games', 'LegendaryHeroes', 'Mods')`. Create the directory
with `fs.ensureDirWritableAsync` if missing.

```js
context.registerModType(
  'fe-lh-usermod',
  25,
  (gameId) => gameId === GAME_ID,
  () => path.join(util.getVortexPath('documents'),
                  'My Games', 'LegendaryHeroes', 'Mods'),
  () => Promise.resolve(false),
  { name: 'Legendary Heroes user mod', mergeMods: true },
);
```

## 3. Installers

### 3.1 Translation / font patch (priority 20, game root)

- Accepts any archive for this game that is not a FOMOD and is not a
  Documents-mod archive.
- Deploys root-relative paths unchanged when the archive already starts with
  `data/`, `Fonts/`, or `FontSwap.ini` (case-insensitive).
- Strips exactly one wrapper folder (`fallenenchantress-tc-v1.0/data/English/…`
  → `data/English/…`), same rule as the Dawn of War extension.
- Refuses (returns `supported: false`) when the archive has no recognisable
  game-root path, so the user sees an error instead of a mod deployed into a
  random subfolder.

### 3.2 Documents mod (priority 15, before the generic installer)

Detection heuristic — needs to be documented for mod authors:

- Top-level folders are a subset of `{Data, Gfx, Movies, Screens}` **and**
  there is no `data/English` path (compare case-insensitively: `Data/English`
  is also a game-root data patch, not a Mods overlay).
- On match, emit `{ type: 'setmodtype', value: 'fe-lh-usermod' }` and copy
  files with their `Data/…` destination preserved.

This heuristic is deliberately conservative. If community mods turn out to use
per-mod subfolders (`Mods/<Name>/Data/…`), adjust the mapping after inspecting
real archives; do not guess now.

## 4. Deployment safety

Verified from Vortex source
(`src/renderer/src/extensions/mod_management/LinkingDeployment.ts`):

- Before linking a mod file over an existing game file, Vortex renames the
  original to `<file>.vortex_backup`.
- Purge (`postLinkPurge`) restores every `*.vortex_backup` file, so a purge
  returns `data/English` to vanilla bytes.
- Deployment fails rather than overwrite when a backup with that name already
  exists — i.e. a stale `.vortex_backup` blocks a second deploy. Advise users
  to purge before re-installing a translation patch.

Implications for this game:

- The engine scans the data root for `*.xml` (the exe contains that glob);
  `foo.xml.vortex_backup` should not match it. **Verify** on first launch (a
  scan error would show in `Documents\My Games\LegendaryHeroes\debug.err`).
- Steam "verify integrity of game files" while a translation is deployed will
  replace the linked files and break the deployment. Document: purge in Vortex,
  then verify, then redeploy.
- `data/English` is 560 MB; deployment is hardlink-based by default, so only
  changed files are duplicated. Copy deployment would duplicate ~560 MB per
  profile — warn if the user's staging folder is on another drive (hardlinks
  require the same volume).

## 5. Enabling mods (`EnableMods`)

Only the `fe-lh-usermod` path needs it. The flag lives in the live
`Prefs.ini` (`Documents\My Games\LegendaryHeroes\Prefs.ini`), not in the game
root `Settings.ini` (shipped defaults). Options, in order of preference:

1. Tell the user to toggle it in-game (Options → Game Options) or edit
   `Prefs.ini` manually. No extension code touches user config.
2. If automation is wanted later, add an explicit "Enable mod support" action
   that reads `Prefs.ini`, flips `EnableMods=0` → `1` under `[GameOptions]`,
   and writes it back atomically. Do **not** do this silently in `setup`, and
   back up the file first.

Translation patches and font patches do **not** need `EnableMods`.

## 6. Conflicts and load order

- Two translation patches target the same `data/English/*.xml` and
  `elemental.str`; they must not be enabled together. Vortex will show a file
  conflict — document that only one language patch is valid at a time.
- A font mod and a translation mod both touch `Fonts/Register.ini` /
  `FontSwap.ini` if they are shipped separately. Ship the font inside the
  translation patch (one mod, one root) to avoid conflicts.
- Content mods (`fe-lh-usermod`) and translation patches can coexist. If the
  game overlays `Mods/` over `data/English` (not verified), an untranslated
  content mod's English strings will appear over the translation; that is
  expected.

## 7. Packaging

Follow `dawn-of-war-de/vortex-ext/`:

```
fallen-enchantress-lh/vortex-ext/
├── Makefile
└── game-fallenenchantresslegendaryheroes/
    ├── info.json
    ├── index.js
    ├── gameart.jpg        # 640×360
    └── DESCRIPTION.md
```

`info.json`:

```json
{
  "name": "Fallen Enchantress: Legendary Heroes",
  "author": "…",
  "version": "0.1.0",
  "description": "Adds Vortex support for Fallen Enchantress: Legendary Heroes (Steam 228260). Deploys data/font replacement mods into the game root and content mods into the Documents Mods overlay.",
  "url": "https://github.com/shc261392/crystal-mods/tree/main/fallen-enchantress-lh/vortex-ext"
}
```

The zip must contain `info.json`, `index.js` and `gameart.jpg` at its root —
Vortex loads it as a CommonJS extension.

## 8. Test checklist (must pass before release)

1. Fresh profile, no mods: Vortex detects the game from Steam and shows the
   correct path.
2. Install a one-line translation test zip (one XML + one `.str` value):
   file lands in `data/English/`, original is `*.vortex_backup`.
3. Launch: game starts, text shows the edited value, `debug.err` has no XML
   parse errors.
4. Purge: files return to vanilla (compare SHA-256 with a pristine backup),
   `.vortex_backup` files are gone.
5. Deploy again, disable the mod: same restore.
6. Font mod: CJK text renders in menus/tooltips, no tofu, no crash.
7. Documents mod: install a `Data/` archive, check it lands under
   `Documents\My Games\LegendaryHeroes\Mods\Data\`, with `EnableMods=1` it is
   loaded, with `0` it is ignored.
8. OneDrive-redirected Documents: repeat step 7 on this machine (the
   `documents` VortexPath must resolve to the OneDrive path).
9. Copy deployment fallback: set staging to another drive, deploy, ensure
   Vortex warns/blocks if hardlinks are impossible.

## 9. Open questions

- Exact Nexus domain string (`fallenenchantresslegendaryheroes` assumed; the
  site returned Cloudflare 403 to automated checks — confirm once in a browser
  before publishing).
- Whether the game re-reads `data/English` at startup only (mods need a
  restart) — assume yes until tested.
- Whether a `Mods/` overlay can hold a per-mod subfolder; if yes, the usermod
  installer may need a `<ModName>/` prefix.
