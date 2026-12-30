# phactory-floor: make setup once, then make try. Only make setup downloads, and only make plugin writes outside of this folder.
# make takes a path with a blank in it for two, and rm would then get the folder above this one.
$(if $(filter 1,$(words $(abspath $(MAKEFILE_LIST)))),,$(error This folder has a blank in its path, which make cannot handle. Please move it to a path without one))
# Each rm below goes to this folder first and names one in it, so nothing that somebody hands in is ever deleted. The shell reads it as a variable, whatever signs it has.
override HERE := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
export HERE
# Our reader, at one commit. EDITOR_FROM=FOLDER takes it from a checkout, and VIM= and MERMAID= do so for its two engines.
EDITOR_FROM ?= https://github.com/axsaucedo/md-editor.git
EDITOR_AT := 8a5af521725ecef77b16d8c9a4e31c6805d889de
export CARGO_NET_OFFLINE ?= true

.PHONY: help setup build run try test lint speed film plugin clean
help: ## what there is
	@grep -hE '^[a-z]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /	/' | expand -t 10
setup: ## once: fetch our reader, its engines and the crates
	@cd "$$HERE" && { [ "$$(git -C deps/md-editor rev-parse HEAD 2>/dev/null)" = $(EDITOR_AT) ] && [ -e deps/md-editor/.git ] || { echo "fetching $(EDITOR_FROM)"; rm -rf deps/md-editor && git init -q deps/md-editor && git -C deps/md-editor fetch -q --depth 1 $(EDITOR_FROM) $(EDITOR_AT) && git -C deps/md-editor checkout -q FETCH_HEAD; }; }
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) $(MAKE) --no-print-directory -C "$$HERE/deps/md-editor" setup
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) cargo fetch --locked --manifest-path "$$HERE/Cargo.toml"
SETUP_OFFLINE ?= false
build: ## the program, into target/release/board
	@cargo build --release --quiet --manifest-path "$$HERE/Cargo.toml"
run: build ## the floor with your own cards, those of ~/.ph/phantom/board
	@$(HERE)/bin/board
try: build ## the floor with made-up cards, in this terminal. Nothing is sent anywhere
	@cd "$$HERE" && rm -rf tmp/try/board && python3 checks/demo.py tmp/try/board && env -u PH_NOTES PH_BIN=/usr/bin/false BOARD_DIR="$$HERE/tmp/try/board" bin/board
# The longest first. Each suite has a folder, sockets and programs of its own in tmp/checks/NAME, so they run side by side: most of their time is waiting.
SUITES := questions starts entries words top seen states typed answers keys asks answered play guard pace work at_once at_key kept row panel ways where unread beside away again gives screen store days options scores mark links project deletes
JOBS ?= 11
test: build ## all checks, side by side, in terminals and a ph of their own. ph has to be installed. What is red beside the others plays once more alone, and red there is red. ONLY="top keys" plays those
	@mkdir -p $(HERE)/tmp/checks; s=$$(date +%s); (cd "$$HERE" && rm -f tmp/checks/*.red); $(MAKE) --no-print-directory -k -j$(JOBS) $(addprefix suite-,$(or $(ONLY),$(SUITES))); bad=$$?; \
	[ $$bad = 0 ] || { bad=0; for r in $$(cd $(HERE)/tmp/checks && ls | sed -n 's/\.red$$//p'); do echo "-- $$r once more, alone"; $(MAKE) --no-print-directory suite-$$r || bad=1; done; }; echo "$$(( $$(date +%s) - s )) seconds"; exit $$bad
suite-%:
	@s=$$(date +%s); python3 $(HERE)/checks/$*.py > $(HERE)/tmp/checks/$*.log 2>&1; bad=$$?; echo "== $* $$(( $$(date +%s) - s )) s$$([ $$bad = 0 ] || { touch $(HERE)/tmp/checks/$*.red; echo ', RED'; })"; [ $$bad = 0 ] || grep -v '^ok' $(HERE)/tmp/checks/$*.log; exit $$bad
lint: ## clippy, no warning allowed
	@cargo clippy --release --quiet --manifest-path $(HERE)/Cargo.toml -- -D warnings
speed: build ## from a key to the finished picture, on a calm Mac
	@python3 $(HERE)/checks/measure.py --brief
film: build ## draw the film of the README anew, without a window. It needs Pillow
	@python3 $(HERE)/docs/film.py
plugin: ## put the command ph work into ~/.ph/plugins/work
	@mkdir -p $(HOME)/.ph/plugins/work && sed 's|FLOOR|$(HERE)|' $(HERE)/plugin/work/plugin.conf > $(HOME)/.ph/plugins/work/plugin.conf && echo "ph work is there: ph work help"
clean: ## what was built and tried
	@cd "$$HERE" && rm -rf target tmp/checks tmp/try tmp/film
