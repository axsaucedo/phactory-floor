# phactory-floor: make setup once, then make try. Only make setup downloads, and only make plugin writes outside of this folder.
HERE := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
# Our reader, at one commit. EDITOR_FROM=FOLDER takes it from a checkout, and VIM= and MERMAID= do so for its two engines.
EDITOR_FROM ?= https://github.com/axsaucedo/md-editor.git
EDITOR_AT := 76e479ebed2b2e6df08ed3146ce72ea08a83c019
EDITOR := $(HERE)/deps/md-editor
export CARGO_NET_OFFLINE ?= true

.PHONY: help setup build run try test lint speed film plugin clean
help: ## what there is
	@grep -hE '^[a-z]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /	/' | expand -t 10
setup: ## once: fetch our reader, its engines and the crates
	@[ "$$(git -C $(EDITOR) rev-parse HEAD 2>/dev/null)" = $(EDITOR_AT) ] && [ -e $(EDITOR)/.git ] || { echo "fetching $(EDITOR_FROM)"; rm -rf $(EDITOR) && git init -q $(EDITOR) && git -C $(EDITOR) fetch -q --depth 1 $(EDITOR_FROM) $(EDITOR_AT) && git -C $(EDITOR) checkout -q FETCH_HEAD; }
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) $(MAKE) --no-print-directory -C $(EDITOR) setup
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) cargo fetch --locked --manifest-path $(HERE)/Cargo.toml
SETUP_OFFLINE ?= false
build: ## the program, into target/release/board
	@cargo build --release --quiet --manifest-path $(HERE)/Cargo.toml
run: build ## the floor with your own cards, those of ~/.ph/phantom/board
	@$(HERE)/bin/board
try: build ## the floor with made-up cards, in this terminal. Nothing is sent anywhere
	@python3 $(HERE)/checks/demo.py $(HERE)/tmp/try/board && env -u PH_NOTES PH_BIN=/usr/bin/false BOARD_DIR=$(HERE)/tmp/try/board $(HERE)/bin/board
test: build ## all checks, in terminals and a ph of their own, about five minutes. ph has to be installed
	@for c in store top guard questions again answers asks keys row typed answered at_once states pace ways gives scores play screen panel beside work days; do echo "== $$c"; python3 $(HERE)/checks/$$c.py || exit 1; done
lint: ## clippy, no warning allowed
	@cargo clippy --release --quiet --manifest-path $(HERE)/Cargo.toml -- -D warnings
speed: build ## from a key to the finished picture, on a calm Mac
	@python3 $(HERE)/checks/measure.py --brief
film: build ## draw the film of the README anew, without a window. It needs Pillow
	@python3 $(HERE)/docs/film.py
plugin: ## put the command ph work into ~/.ph/plugins/work
	@mkdir -p $(HOME)/.ph/plugins/work && sed 's|FLOOR|$(HERE)|' $(HERE)/plugin/work/plugin.conf > $(HOME)/.ph/plugins/work/plugin.conf && echo "ph work is there: ph work help"
clean: ## what was built and tried
	@rm -rf $(HERE)/target $(HERE)/tmp/checks $(HERE)/tmp/try $(HERE)/tmp/film
