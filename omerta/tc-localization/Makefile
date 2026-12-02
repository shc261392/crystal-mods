# Makefile — Omerta: City of Gangsters Traditional Chinese patch
#
# Canonical build (same command for every release):
#   make build
#
# Requires the game install (read-only), the `hpk` tool
# (https://github.com/nickelc/hpk) and a completed translation state.
# Font generation is a separate, optional step (`make fonts`); the generated
# fonts are committed under assets/fonts/.

GAME_DIR ?= /mnt/d/SteamLibrary/steamapps/common/Omerta
HPK ?= hpk
PYTHON ?= python3
TRANSLATE_PYTHON ?= $(PYTHON)
FONT_PYTHON ?= .venv-font/bin/python
VERSION ?= 0.1.0
DIST := dist
PAYLOAD := payload
PKG := omerta-tc-v$(VERSION).zip

NOTO_VF := .cache/NotoSansTC-VF.ttf
NOTO_URL := https://github.com/notofonts/noto-cjk/raw/main/Sans/Variable/TTF/Subset/NotoSansTC-VF.ttf
NOTO_SHA256 := ac091cc8cd19e848202afc8fe6d3809b4526c8fdbdb4be82da20c4f785949591

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-z._-]+:.*?##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*##"}; {printf "  %-16s %s\n", $$1, $$2}'

.PHONY: source
source: ## Re-extract strings from the installed game (writes source.jsonl + layout.json)
	$(PYTHON) scripts/extract.py --game-dir "$(GAME_DIR)" --hpk "$(HPK)"

.PHONY: translate
translate: ## Machine-translate pending units (resumable, checkpointed, OpenCC-converted)
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/bulk_translate.py translation
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/to_traditional.py translation

.PHONY: qa
qa: ## Check the translation state for broken placeholders/tags
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/qa.py translation

.PHONY: clean-payload
clean-payload:
	rm -rf $(PAYLOAD)

.PHONY: apply
apply: clean-payload ## Rebuild Local/English.hpk with translated CSV into payload/
	$(PYTHON) scripts/apply.py --game-dir "$(GAME_DIR)" --hpk "$(HPK)"

.PHONY: assets
assets: ## Rebuild Packs/Fonts.hpk and Packs/CommonAssets.hpk into payload/
	$(PYTHON) scripts/build_font_assets.py --game-dir "$(GAME_DIR)" --hpk "$(HPK)"

$(NOTO_VF):
	@mkdir -p $(dir $(NOTO_VF))
	curl -L --fail --retry 3 -o $@ "$(NOTO_URL)"
	@echo "$(NOTO_SHA256)  $@" | sha256sum -c -

.PHONY: fontenv
fontenv: ## Create a local venv with fontTools for `make fonts`
	uv venv .venv-font
	uv pip install --python .venv-font/bin/python fonttools

.PHONY: fonts
fonts: $(NOTO_VF) ## Regenerate the committed CJK subset fonts
	$(FONT_PYTHON) scripts/build_font_assets.py --game-dir "$(GAME_DIR)" --hpk "$(HPK)" --generate --source-vf $(NOTO_VF)

.PHONY: package
package: ## Build the deterministic mod zip
	$(PYTHON) ../../tools/python/tc-package/package_zip.py --payload $(PAYLOAD) --out $(DIST)/$(PKG)

.PHONY: build
build: qa apply assets package ## Canonical build: QA + apply + fonts + zip

.PHONY: verify
verify: ## List the rebuilt HPK members in the payload
	$(HPK) list $(PAYLOAD)/Local/English.hpk
	$(HPK) list $(PAYLOAD)/Packs/Fonts.hpk
	$(HPK) list $(PAYLOAD)/Packs/CommonAssets.hpk | head -20

.PHONY: clean
clean: ## Remove generated payload and dist
	rm -rf $(PAYLOAD) $(DIST)
