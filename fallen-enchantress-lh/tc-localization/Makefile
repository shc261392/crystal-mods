# Makefile — Fallen Enchantress: Legendary Heroes Traditional Chinese patch
#
# Canonical build (same command for every release):
#   make build
#
# Requires the game install (read-only) and a completed translation state.
# Font generation is a separate, optional step (`make fonts`) because it needs
# fontTools; the generated fonts are committed under assets/fonts/.

GAME_DIR ?= /mnt/d/SteamLibrary/steamapps/common/FE Legendary Heroes
PYTHON ?= python3
TRANSLATE_PYTHON ?= $(PYTHON)
FONT_PYTHON ?= .venv-font/bin/python
VERSION ?= 0.1.9
STR_ENCODING ?= cp950
XML_ENCODING ?= cp950
WRAP_WIDTH ?= 23
RAISE_BUTTONS ?= 12
DIST := dist
PAYLOAD := payload
PKG := fallen-enchantress-lh-tc-v$(VERSION).zip

NOTO_VF := .cache/NotoSansTC-VF.ttf
NOTO_URL := https://github.com/notofonts/noto-cjk/raw/main/Sans/Variable/TTF/Subset/NotoSansTC-VF.ttf
NOTO_SHA256 := ac091cc8cd19e848202afc8fe6d3809b4526c8fdbdb4be82da20c4f785949591

NOTO_SERIF_VF := .cache/NotoSerifTC-VF.ttf
NOTO_SERIF_URL := https://github.com/notofonts/noto-cjk/raw/main/Serif/Variable/TTF/Subset/NotoSerifTC-VF.ttf
NOTO_SERIF_SHA256 := c2f466b741797d917aff27089f1c2eba2fe42c46ca410e2dbd39a8e95d0e5e3a

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-z._-]+:.*?##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*##"}; {printf "  %-16s %s\n", $$1, $$2}'

.PHONY: source
source: ## Re-extract strings from the installed game (writes source.jsonl + layout.json)
	$(PYTHON) scripts/extract.py --game-dir "$(GAME_DIR)"

.PHONY: translate
translate: ## Machine-translate pending units (resumable, checkpointed, OpenCC-converted)
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/bulk_translate.py translation
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/to_traditional.py translation

.PHONY: qa
qa: ## Check the translation state for broken placeholders/tags
	$(TRANSLATE_PYTHON) ../../tools/python/translation-tool/scripts/qa.py translation

.PHONY: review
review: ## Export glossary/review TSVs to review/
	$(PYTHON) scripts/export_review.py --project . --layout layout.json --out review

.PHONY: ui
ui: apply ## Translate SDNXL UI XML strings into payload/
	$(PYTHON) scripts/apply_ui.py --game-dir "$(GAME_DIR)" --raise-buttons $(RAISE_BUTTONS)

.PHONY: clean-payload
clean-payload:
	rm -rf $(PAYLOAD)

.PHONY: apply
apply: clean-payload ## Write translated XML/STR files into payload/
	$(PYTHON) scripts/apply.py --game-dir "$(GAME_DIR)" \
		--str-encoding "$(STR_ENCODING)" --xml-encoding "$(XML_ENCODING)" \
		--wrap-width "$(WRAP_WIDTH)"

.PHONY: assets
assets: ## Copy fonts + write Register.ini/FontSwap.ini into payload/
	$(PYTHON) scripts/build_font_assets.py

$(NOTO_VF):
	@mkdir -p $(dir $(NOTO_VF))
	curl -L --fail --retry 3 -o $@ "$(NOTO_URL)"
	@echo "$(NOTO_SHA256)  $@" | sha256sum -c -

$(NOTO_SERIF_VF):
	@mkdir -p $(dir $(NOTO_SERIF_VF))
	curl -L --fail --retry 3 -o $@ "$(NOTO_SERIF_URL)"
	@echo "$(NOTO_SERIF_SHA256)  $@" | sha256sum -c -

.PHONY: fontenv
fontenv: ## Create a local venv with fontTools for `make fonts`
	uv venv .venv-font
	uv pip install --python .venv-font/bin/python fonttools

.PHONY: fonts
fonts: $(NOTO_VF) $(NOTO_SERIF_VF) ## Regenerate the committed CJK subset fonts
	$(FONT_PYTHON) scripts/build_font_assets.py --generate --source-vf $(NOTO_VF) --serif-vf $(NOTO_SERIF_VF)

.PHONY: package
package: ## Build the deterministic mod zip
	$(PYTHON) ../../tools/python/tc-package/package_zip.py --payload $(PAYLOAD) --out $(DIST)/$(PKG)

.PHONY: build
build: qa apply assets ui package ## Canonical build: QA + apply + fonts + UI + zip

.PHONY: clean
clean: ## Remove generated payload and dist
	rm -rf $(PAYLOAD) $(DIST)
