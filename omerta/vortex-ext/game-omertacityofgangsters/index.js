/**
 * Vortex Game Extension — Omerta: City of Gangsters
 *
 * Steam App ID : 208520
 * Nexus domain : omertacityofgangsters
 * Main exe     : OmertaSteam.exe
 *
 * Single deployment root
 * ----------------------
 * Everything text/font related lives under the game root:
 *
 *   Local/English.hpk        CurrentLanguage/Game.csv + cyrillic font
 *   Packs/Fonts.hpk          font members
 *   Packs/CommonAssets.hpk   DroidSans + cyrillic font members
 *   Packs/Lua.hpk            FontStyles.lua (only if repacking)
 *
 * The extension only deploys files. Rebuilding HPKs stays in the mod build
 * pipeline (the Rust `hpk` tool), so Vortex never produces an archive the
 * engine might reject.
 *
 * Bare `English.hpk` / `Game.csv` archives are deliberately rejected: without
 * their `Local/` or `Packs/` parent the destination is ambiguous. Mod authors
 * must mirror the game root.
 */

'use strict';

const path = require('path');
const { fs, util } = require('vortex-api');

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const GAME_ID = 'omertacityofgangsters';
const STEAM_APP_ID = '208520';
const GAME_NAME = 'Omerta: City of Gangsters';
const GAME_EXE = 'OmertaSteam.exe';

/**
 * First-level directories that identify a game-root-relative archive.
 * `textures` is matched as a prefix because the shipped layout uses
 * `Textures`, `Textures1`, … variants.
 */
const ROOT_DIRS = [
  'packs',
  'local',
  'dlc',
  'lua',
  'data',
  'shaders',
  'ui',
  'movies',
  'maps',
  'binassets',
  'commonassets',
  'sounds',
  'music',
];
const ROOT_DIR_PREFIXES = ['textures'];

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
  return ROOT_DIRS.includes(lower) || ROOT_DIR_PREFIXES.some((prefix) => lower.startsWith(prefix));
}

/**
 * If every file lives under one shared top-level folder, return
 * `{ source, destination }` pairs with that wrapper removed. Otherwise null.
 * A single folder that is itself a deployment root (`Local/`, `Packs/`, …) is
 * not a wrapper.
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
    const first = file.split('/')[0].toLowerCase();
    if (!file.includes('/')) {
      return false;
    }
    return ROOT_DIRS.includes(first) || ROOT_DIR_PREFIXES.some((prefix) => first.startsWith(prefix));
  });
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
  return fs.ensureDirWritableAsync(discovery.path);
}

// ---------------------------------------------------------------------------
// Installer: game-root patch  (priority 20)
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

  // Reject bare `English.hpk` / `Game.csv` and other unrecognisable layouts so
  // the author gets a clear error instead of a file in a random folder.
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
    requiredFiles: [GAME_EXE, 'Local/English.hpk'],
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

  // Generic installer for translation / font / data patches. FOMOD archives
  // are declined so Vortex can show its built-in installer UI.
  context.registerInstaller('omerta-root', 20, testModContent, installModContent);

  return true;
}

module.exports = { default: main };
