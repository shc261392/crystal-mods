/**
 * Vortex Game Extension — Fallen Enchantress: Legendary Heroes
 *
 * Steam App ID : 228260
 * Nexus domain : fallenenchantresslegendaryheroes
 * Main exe     : LegendaryHeroes.exe
 *
 * Two deployment roots
 * --------------------
 *  1. Game root (default mod type, queryModPath '.')
 *       data/English/**.xml, elemental.str, Fonts/**, FontSwap.ini
 *       Used by translation and font replacement patches.
 *
 *  2. Documents user-mod overlay (mod type `fe-lh-usermod`)
 *       <Documents>\My Games\LegendaryHeroes\Mods\{Data,Gfx,Movies,Screens}
 *       Used by content mods; requires EnableMods=1 in Prefs.ini.
 *
 * The Documents folder is resolved through util.getVortexPath('documents')
 * because the game itself uses SHGetFolderPathA (Documents may be redirected,
 * e.g. to OneDrive). Never hard-code %USERPROFILE%\Documents.
 */

'use strict';

const path = require('path');
const { fs, util } = require('vortex-api');

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const GAME_ID = 'fallenenchantresslegendaryheroes';
const STEAM_APP_ID = '228260';
const GAME_NAME = 'Fallen Enchantress: Legendary Heroes';
const GAME_EXE = 'LegendaryHeroes.exe';

/**
 * Content mods are loaded by the game from the user-profile Documents folder,
 * not from the install directory. Path is relative to the resolved Documents
 * known folder.
 */
const USERMOD_TYPE = 'fe-lh-usermod';
const USERMOD_SUBPATH = path.join('My Games', 'LegendaryHeroes', 'Mods');

/** Game-root directories that identify a translation / font patch. */
const ROOT_DIRS = ['data', 'fonts', 'sdnxl'];

/** Game-root files that identify a translation / font patch. */
const ROOT_FILES = ['fontswap.ini', 'elemental.str'];

/** Top-level folders used by the game's Documents Mods overlay. */
const MODS_TOP_DIRS = ['data', 'gfx', 'movies', 'screens'];

// ---------------------------------------------------------------------------
// Path helpers
// ---------------------------------------------------------------------------

/** Normalise archive paths to forward slashes and drop directory entries. */
function normalizeFiles(files) {
  return files.map((file) => file.replace(/\\/g, '/')).filter((file) => file && !file.endsWith('/'));
}

/** Unique first path segments, in archive order. */
function topLevelSegments(files) {
  return [...new Set(files.map((file) => file.split('/')[0]).filter(Boolean))];
}

/** True when a first path segment is itself a deployment root. */
function isRootSegment(segment) {
  const lower = segment.toLowerCase();
  return ROOT_DIRS.includes(lower) || MODS_TOP_DIRS.includes(lower);
}

/**
 * If every file lives under one shared top-level folder, return
 * `{ source, destination }` pairs with that wrapper removed. Otherwise null.
 *
 * A loose file at the archive root (e.g. `elemental.str`) means there is no
 * wrapper, so this returns null and the caller deploys as-is. A single folder
 * that is itself a deployment root (`data/`, `Fonts/`, `Gfx/`, …) is also not
 * a wrapper.
 */
function stripOneWrapper(files) {
  const tops = topLevelSegments(files);
  if (tops.length !== 1) {
    return null;
  }

  const wrapper = tops[0];
  if (isRootSegment(wrapper)) {
    return null;
  }
  if (!files.every((file) => file.startsWith(`${wrapper}/`))) {
    return null;
  }

  return files.map((file) => ({
    source: file,
    destination: path.posix.relative(wrapper, file),
  }));
}

/** True when the archive contains a recognisable game-root path. */
function hasKnownRoot(files) {
  return files.some((file) => {
    const lower = file.toLowerCase();
    if (ROOT_DIRS.some((dir) => lower.startsWith(`${dir}/`))) {
      return true;
    }
    return !lower.includes('/') && ROOT_FILES.includes(lower);
  });
}

/**
 * True when the file list looks like the game's Documents Mods overlay:
 * every top-level folder is one of Data/Gfx/Movies/Screens and there is no
 * `data/English` tree (which is a game-root translation patch instead).
 */
function isModsOverlay(files) {
  if (files.length === 0) {
    return false;
  }
  if (files.some((file) => /^data\/english\//i.test(file))) {
    return false;
  }
  return files.every((file) => MODS_TOP_DIRS.includes(file.split('/')[0].toLowerCase()));
}

function hasFomodInstaller(files) {
  return files.some((file) => {
    const normalized = file.replace(/\\/g, '/');
    return (
      path.basename(normalized).toLowerCase() === 'moduleconfig.xml' &&
      path.basename(path.dirname(normalized)).toLowerCase() === 'fomod'
    );
  });
}

/** Resolve the Documents Mods overlay path. */
function resolveUserModsPath() {
  return path.join(util.getVortexPath('documents'), USERMOD_SUBPATH);
}

// ---------------------------------------------------------------------------
// Game discovery / setup
// ---------------------------------------------------------------------------

function findGame() {
  return util.GameStoreHelper.findByAppId([STEAM_APP_ID]).then((game) => game.gamePath);
}

/**
 * Launch through Steam so the overlay is injected; non-Steam stores keep the
 * default direct launch.
 */
function requiresLauncher(_gamePath, store) {
  return Promise.resolve(store === 'steam' ? { launcher: 'steam' } : undefined);
}

function prepareForModding(discovery) {
  return fs
    .ensureDirWritableAsync(discovery.path)
    // Best effort: the overlay is optional, so a failure to create it must not
    // block deploying game-root mods.
    .then(() => fs.ensureDirWritableAsync(resolveUserModsPath()).catch(() => undefined));
}

// ---------------------------------------------------------------------------
// Installer: Documents overlay mod  (priority 15, runs first)
// ---------------------------------------------------------------------------

function testUserModContent(files, gameId) {
  if (gameId !== GAME_ID) {
    return Promise.resolve({ supported: false, requiredFiles: [] });
  }

  const normalized = normalizeFiles(files);
  if (hasFomodInstaller(normalized)) {
    return Promise.resolve({ supported: false, requiredFiles: [] });
  }

  const stripped = stripOneWrapper(normalized);
  const candidates = stripped ? stripped.map((entry) => entry.destination) : normalized;

  return Promise.resolve({ supported: isModsOverlay(candidates), requiredFiles: [] });
}

function installUserModContent(files) {
  const normalized = normalizeFiles(files);
  const stripped = stripOneWrapper(normalized);
  const entries = stripped || normalized.map((file) => ({ source: file, destination: file }));

  const instructions = entries.map((entry) => ({
    type: 'copy',
    source: entry.source,
    destination: entry.destination,
  }));
  instructions.unshift({ type: 'setmodtype', value: USERMOD_TYPE });

  return Promise.resolve({ instructions });
}

// ---------------------------------------------------------------------------
// Installer: game-root translation / font patch  (priority 20)
// ---------------------------------------------------------------------------

function testModContent(files, gameId) {
  if (gameId !== GAME_ID) {
    return Promise.resolve({ supported: false, requiredFiles: [] });
  }

  const normalized = normalizeFiles(files);
  if (hasFomodInstaller(normalized)) {
    return Promise.resolve({ supported: false, requiredFiles: [] });
  }

  const stripped = stripOneWrapper(normalized);
  const candidates = stripped ? stripped.map((entry) => entry.destination) : normalized;

  // Documents-overlay archives are handled by the dedicated installer above.
  if (isModsOverlay(candidates)) {
    return Promise.resolve({ supported: false, requiredFiles: [] });
  }

  // Reject archives with no recognisable game-root path so the user sees an
  // error instead of a mod deployed into a random subfolder.
  return Promise.resolve({ supported: hasKnownRoot(candidates), requiredFiles: [] });
}

function installModContent(files) {
  const normalized = normalizeFiles(files);
  const stripped = stripOneWrapper(normalized);
  const entries = stripped || normalized.map((file) => ({ source: file, destination: file }));

  return Promise.resolve({
    instructions: entries.map((entry) => ({
      type: 'copy',
      source: entry.source,
      destination: entry.destination,
    })),
  });
}

// ---------------------------------------------------------------------------
// Main entry point
// ---------------------------------------------------------------------------

function main(context) {
  context.registerGame({
    id: GAME_ID,
    name: GAME_NAME,
    mergeMods: true,
    queryPath: findGame,
    supportedTools: [],
    queryModPath: () => '.',
    logo: 'gameart.jpg',
    executable: () => GAME_EXE,
    requiredFiles: [GAME_EXE],
    requiresLauncher,
    setup: prepareForModding,
    environment: {
      SteamAPPId: STEAM_APP_ID,
    },
    details: {
      steamAppId: STEAM_APP_ID,
      nexusPageId: GAME_ID,
    },
  });

  // Mod type: content mods deployed to the Documents Mods overlay.
  context.registerModType(
    USERMOD_TYPE,
    25,
    (gameId) => gameId === GAME_ID,
    () => resolveUserModsPath(),
    () => Promise.resolve(false),
    { name: 'Legendary Heroes user mod', mergeMods: true },
  );

  // Installer for Documents overlay archives (runs before the generic one).
  context.registerInstaller('fe-lh-usermod', 15, testUserModContent, installUserModContent);

  // Generic installer for game-root translation / font patches. FOMOD archives
  // are declined so Vortex can show its built-in installer UI.
  context.registerInstaller('fe-lh-root', 20, testModContent, installModContent);

  return true;
}

module.exports = { default: main };
