# Makefile — Vortex extension packaging
#
# The game extension is a CommonJS module that Vortex loads at startup.
# It must be packaged as a ZIP containing:
#   - info.json (manifest)
#   - index.js (extension code)
#   - gameart.jpg (640×360 game art)

GAME_ID := fallenenchantresslegendaryheroes
EXT_FOLDER := game-$(GAME_ID)
VERSION ?= $(shell sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' $(EXT_FOLDER)/info.json | head -n 1)
PKG_NAME := vortex-$(GAME_ID)-v$(VERSION)
DIST_DIR := dist

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-z._-]+:.*?##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*##"}; {printf "  %-20s %s\n", $$1, $$2}'

.PHONY: check
check: ## Syntax-check index.js and validate info.json
	@node --check "$(EXT_FOLDER)/index.js"
	@node -e "JSON.parse(require('fs').readFileSync('$(EXT_FOLDER)/info.json', 'utf8'))"
	@echo "✓ index.js and info.json are valid"

.PHONY: clean
clean: ## Remove dist/ folder
	rm -rf "$(DIST_DIR)"

.PHONY: package
package: clean ## Build distributable Vortex extension ZIP
	@mkdir -p "$(DIST_DIR)"
	@if command -v node >/dev/null 2>&1; then \
	  node --check "$(EXT_FOLDER)/index.js"; \
	else \
	  echo "node not found; skipping JS syntax check"; \
	fi
	@echo "Packaging $(PKG_NAME).zip ..."
	@cd "$(EXT_FOLDER)" && \
	  zip -r "../$(DIST_DIR)/$(PKG_NAME).zip" . \
	    -x "*.DS_Store" \
	    -x "*.md" \
	    -x ".git*"
	@ls -lh "$(DIST_DIR)/$(PKG_NAME).zip"
	@echo "✓ $(DIST_DIR)/$(PKG_NAME).zip"
