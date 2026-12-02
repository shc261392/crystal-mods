# Vortex extension design — Omerta: City of Gangsters

Status: implemented in [`../vortex-ext/`](../vortex-ext/) as a v0.1.0 scaffold
(2026-12-02). The design below is the reference for that code; live-Vortex
testing is still pending (see the checklist in section 8).
Vortex API facts were checked against `Nexus-Mods/vortex` (`master`, December
2026) and the working extension in `dawn-of-war-de/vortex-ext/`.

## 1. Registration

| Setting | Value |
| --- | --- |
| Vortex game id | `omertacityofgangsters` (must match the Nexus domain) |
| Display name | Omerta: City of Gangsters |
| Steam App ID | `208520` |
| Executable | `OmertaSteam.exe` |
| Required files | `OmertaSteam.exe`, `Local/English.hpk` |
| Mod path (`queryModPath`) | `'.'` (game root) |
| `mergeMods` | `true` |
| Nexus page id | `omertacityofgangsters` |

```js
context.registerGame({
  id: GAME_ID,
  name: 'Omerta: City of Gangsters',
  mergeMods: true,
  queryPath: () => util.GameStoreHelper.findByAppId(['208520'])
    .then((g) => g.gamePath),
  queryModPath: () => '.',
  logo: 'gameart.jpg',
  executable: () => 'OmertaSteam.exe',
  requiredFiles: ['OmertaSteam.exe', 'Local/English.hpk'],
  requiresLauncher: (_p, store) =>
    Promise.resolve(store === 'steam' ? { launcher: 'steam' } : undefined),
  setup: (discovery) => fs.ensureDirWritableAsync(discovery.path),
  environment: { SteamAPPId: '208520' },
  details: { steamAppId: '208520', nexusPageId: GAME_ID },
});
```

GOG's build is reported to use the same layout (`Local/`, `Packs/`); this was
not verified here, and supporting GOG is optional.

## 2. One deployment root is enough

Everything text/font related lives under the game root:

```
Packs/Fonts.hpk              # font members
Packs/CommonAssets.hpk       # DroidSans + cyrillic font members
Packs/Lua.hpk                # FontStyles.lua (only if repacking)
Local/English.hpk            # CurrentLanguage/Game.csv (+ cyrillic font)
Dlc/*.hpk                    # no localization members (verified)
```

The game has no verified user-data mod folder: `Documents\My Games\Omerta` does
not exist on this machine (the game has never been run), and no mod-folder
string was found in the exe. A single `queryModPath: '.'` mod type therefore
covers translation, font and data patches (`mergeMods: true` so files merge
into one deployment). If a user-data mod folder is discovered later, add a
second mod type — do not change the root type.

## 3. Installer

One generic installer (priority 20):

- Accepts archives for this game, except FOMOD (let Vortex handle those).
- Recognises root-relative paths when the first segment (case-insensitive) is
  one of: `Packs`, `Local`, `Dlc`, `Lua`, `Data`, `Shaders`, `UI`, `Movies`,
  `Maps`, `BinAssets`, `CommonAssets`, `Textures*`, `Sounds`, `Music`.
- Strips exactly one wrapper folder, so both
  `omerta-tc-v1/Packs/Fonts.hpk` and `Packs/Fonts.hpk` deploy correctly.
- Falls back to deploying as-is only when the archive contains a single
  wrapper folder plus known content; otherwise returns `supported: false` with
  a message telling the author to mirror the game root.

Do **not** try to auto-detect "bare `English.hpk`" or "bare `Game.csv`" and
guess a destination. A patch that ships only those two files is ambiguous and
should be rejected with a clear error; the supported format is a `Local/` tree
containing `English.hpk` (or a rebuilt `Packs/Fonts.hpk`).

## 4. Deployment safety

Vortex's default linking deployment backs up a pre-existing target file to
`<file>.vortex_backup` before linking, and purge restores those backups
(verified in `src/renderer/src/extensions/mod_management/LinkingDeployment.ts`,
`BACKUP_TAG = ".vortex_backup"`). For Omerta that means:

- Replacing `Local/English.hpk` is reversible: purge restores the retail
  archive.
- A corrupt or wrong-version HPK is expected to crash the game at startup
  (HPKs are loaded eagerly; not yet observed). Keep the mod zip's HPK built
  from the current Steam build (`157403` at the time of writing) and state the
  build in the mod page.
- Steam "verify integrity" while a mod is deployed will overwrite the linked
  HPK and break the deployment. Purge first.
- HPK mods are a few hundred KB to a few MB (`Local/English.hpk` 405 KB,
  `Packs/Fonts.hpk` 2.6 MB); hardlink deployment avoids duplicating them. If
  the staging folder is on another drive, Vortex must fall back to copy
  deployment and the user pays the space cost — warn in the mod description.
- The engine builds one `Local/<Language>.hpk` path, so
  `English.hpk.vortex_backup` is not opened (inference from the exe's `Local/`
  + `.hpk` strings); stale backups are harmless, but purge before updating.

## 5. Font strategy in the extension

Do **not** implement font injection in JS. The extension only deploys files;
the mod author ships a rebuilt `Packs/Fonts.hpk` (or `Packs/Lua.hpk` for the
`FontStyles` route). Rationale:

- Rebuilding HPKs in Node would duplicate the `hpk` Rust tool and risk
  producing archives the engine rejects.
- Vortex should stay a deployer; the mod zip is the unit that gets versioned
  and tested.

If a future mod wants to ship a loose font, the engine still needs to be told
to load it; until loose-file loading is proven for this game, a repacked HPK is
the safe route.

## 6. Conflicts and load order

- Two localization patches replace the same `Local/English.hpk` → Vortex file
  conflict; only one can win. Document "one language patch at a time".
- A font-only mod and a text-only mod both rebuild `Packs/Fonts.hpk` /
  `Local/English.hpk`; they are independent files and can coexist, but a
  font mod that also rebuilds `Local/English.hpk` conflicts with the text mod.
  Recommend one combined zh-TW package.
- DLC archives are untouched by text patches; if a future DLC ships its own
  `CurrentLanguage`, the patch must be rebuilt to include it.

## 7. Packaging

Same layout as `dawn-of-war-de/vortex-ext/`:

```
omerta/vortex-ext/
├── Makefile
└── game-omertacityofgangsters/
    ├── info.json
    ├── index.js
    ├── gameart.jpg        # 640×360
    └── DESCRIPTION.md
```

`info.json` must have `name`, `author`, `version`, `description`, `url`, and
the zip must place `info.json`, `index.js`, `gameart.jpg` at its root.

## 8. Test checklist

1. Vortex detects the Steam install (`Local/English.hpk` required file).
2. Install a test zip with a one-string `Game.csv` change inside a rebuilt
   `English.hpk`; confirm the file lands at `Local/English.hpk` and the
   original is `.vortex_backup`.
3. Launch: main menu renders, the edited string shows the new text, no crash.
4. Purge: `Local/English.hpk` hash matches the retail file, backup gone.
5. Re-deploy, disable mod, purge again.
6. Font build: CJK glyphs render in menu, HUD, tooltips, subtitles.
7. Copy-deployment fallback when staging is on another drive.
8. Verify `Dlc/*.hpk` still loads (start a DLC mission).
9. Verify with Steam in offline mode (language/DLC detection is expected to go
   through Steam, but this is unverified).

## 9. Open questions

- Exact Nexus domain string (`omertacityofgangsters` assumed; Cloudflare 403
  to automated checks — confirm in a browser before publishing).
- Whether the engine re-scans `Local/` at startup only (assume yes).
- Whether a rebuilt HPK with different member order is accepted (test with a
  one-string archive before translating everything).
- Whether the game reads the language name from Steam or the registry; if a
  user can switch to `Italian.hpk`, a zh-TW patch could ship as
  `Local/Chinese.hpk` instead of replacing English. Not verified and not
  recommended as the primary path — replacing English works on this
  English-only depot.
