# phantom-floor: make setup once, then make try. Only make setup downloads, and only make plugin writes outside of this folder.
# make takes a path with a blank in it for two, and rm would then get the folder above this one.
$(if $(filter 1,$(words $(abspath $(MAKEFILE_LIST)))),,$(error This folder has a blank in its path, which make cannot handle. Please move it to a path without one))
# Each rm below goes to this folder first and names one in it, so nothing that somebody hands in is ever deleted. The shell reads it as a variable, whatever signs it has.
override HERE := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
export HERE
# Our reader, at one commit. EDITOR_FROM=FOLDER takes it from a checkout, and VIM= and MERMAID= do so for its two engines.
EDITOR_FROM ?= https://github.com/axsaucedo/md-editor.git
EDITOR_AT := a896a4433be676bde1230ae09f06b35ad11cce5f
export CARGO_NET_OFFLINE ?= true

.PHONY: help setup build run try quick test lint slower speed film plugin clean
help: ## what there is
	@grep -hE '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /	/' | expand -t 10
setup: ## once: fetch our reader, its engines and the crates
	@cd "$$HERE" && { [ "$$(git -C deps/md-editor rev-parse HEAD 2>/dev/null)" = $(EDITOR_AT) ] && [ -e deps/md-editor/.git ] || { echo "fetching $(EDITOR_FROM)"; rm -rf deps/md-editor && git init -q deps/md-editor && git -C deps/md-editor fetch -q --depth 1 $(EDITOR_FROM) $(EDITOR_AT) && git -C deps/md-editor checkout -q FETCH_HEAD; }; }
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) $(MAKE) --no-print-directory -C "$$HERE/deps/md-editor" setup
	@CARGO_NET_OFFLINE=$(SETUP_OFFLINE) cargo fetch --locked --manifest-path "$$HERE/Cargo.toml"
SETUP_OFFLINE ?= false
build: ## the program, into target/release/board
	@cargo build --release --quiet --manifest-path "$$HERE/Cargo.toml"
	@# Of which commit it is, for ph work. With changes that are in no commit nobody can say.
	@cd "$$HERE" && mkdir -p target/release && { git diff --quiet HEAD 2>/dev/null && git rev-parse HEAD || echo; } > target/release/board.at
run: build ## the floor with your own cards, those of ~/.ph/phantom/floor
	@$(HERE)/bin/board
try: build ## the floor with made-up cards, in this terminal. Nothing is sent anywhere
	@cd "$$HERE" && rm -rf tmp/try/board && python3 checks/demo.py tmp/try/board && env -u PH_NOTES PH_BIN=/usr/bin/false BOARD_DIR="$$HERE/tmp/try/board" bin/board
# The longest first. Each suite has a folder, sockets and programs of its own in tmp/checks/NAME, so they run side by side: most of their time is waiting.
# A long suite is in pieces: words-1 is checks/words.py with FLOOR_PIECE=1, and ONLY=words still plays all of it. PIECED is what is listed only by its pieces.
SUITES := questions play gifs answers keys asks typed store states row answered entries-1 order whose links top-2 top-3 kept words-4 at_key-1 top-1 seen-1 words-1 at_key-2 entries-2 words-2 fast work-1 work-2 words-3 seen-3 screen away seen-2 at_key-4 at_key-3 guard at_once each_key restarts pace soon words-5 unread scores entries-3 panel again starts mark where pieces ways gives which_card project beside top-4 options moved key_time deletes
PIECED = $(sort $(foreach s,$(SUITES),$(if $(findstring -,$s),$(firstword $(subst -, ,$s)))))
JOBS ?= 11
quick: build ## after each change: the board without a terminal, the checks that find the most for their time, in seconds
	@python3 $(HERE)/checks/fast.py quick
# What judges time plays only on GitHub's Macs: no test gets this one for itself, and beside others its seconds say nothing. GitHub sets GITHUB_ACTIONS in each run.
TIMED := at_once each_key key_time pace soon
LEFT_OUT := $(if $(GITHUB_ACTIONS),,$(TIMED))
PLAYED = $(filter-out $(LEFT_OUT),$(or $(ONLY),$(SUITES)))
test: build ## all checks, side by side, in terminals and a ph of their own. ph has to be installed. What is red beside the others plays once more alone, and red there is red. ONLY="top keys" plays those
	@mkdir -p $(HERE)/tmp/checks; s=$$(date +%s); (cd "$$HERE" && rm -f tmp/checks/*.red); bad=0; \
	$(if $(filter $(LEFT_OUT),$(or $(ONLY),$(SUITES))),echo "left out: $(filter $(LEFT_OUT),$(or $(ONLY),$(SUITES))). What judges time plays only on GitHub's Macs";) \
	$(if $(PLAYED),$(MAKE) --no-print-directory -k -j$(JOBS) $(addprefix suite-,$(PLAYED)) || bad=1;) \
	[ $$bad = 0 ] || { bad=0; for r in $$(cd $(HERE)/tmp/checks && ls | sed -n 's/\.red$$//p'); do echo "-- $$r once more, alone"; $(MAKE) --no-print-directory suite-$$r || bad=1; done; }; echo "$$(( $$(date +%s) - s )) seconds"; exit $$bad
# One that hangs is ended and red. One that says nothing has checked nothing, so it is red too. The longest takes 6 minutes on a loaded Mac.
suite-%:
	@s=$$(date +%s); FLOOR_PIECE=$(or $(word 2,$(subst -, ,$*)),0) perl -e 'alarm 900; exec @ARGV' python3 $(HERE)/checks/$(firstword $(subst -, ,$*)).py > $(HERE)/tmp/checks/$*.log 2>&1; bad=$$?; [ $$bad != 142 ] || echo 'FAIL it was ended, after 15 minutes' >> $(HERE)/tmp/checks/$*.log; [ $$bad != 0 ] || grep -q . $(HERE)/tmp/checks/$*.log || { echo 'FAIL it said nothing' > $(HERE)/tmp/checks/$*.log; bad=1; }; echo "== $* $$(( $$(date +%s) - s )) s$$([ $$bad = 0 ] || { touch $(HERE)/tmp/checks/$*.red; echo ', RED'; })"; if [ $$bad = 0 ]; then grep '^left out' $(HERE)/tmp/checks/$*.log; else grep -v '^ok' $(HERE)/tmp/checks/$*.log; fi; exit $$bad
# test-all is test and the rest: the selection through ph's real shader, which needs a checkout of ph with its tmp/venv. The fast checks go first, and where they are red the others do not begin. PH_SOURCE names that checkout. Without it the first one that fits is taken from the folders beside the main folder of this project. An older ph, whose own check could start a real phantom, is refused. What judges time comes last, 1 after the other.
# Not in it: through.py and docs/film.py draw pictures for a person and cannot be red. hand, house, demo and day are what the checks use. reader.py plays one case that a person names, to look for a fault in the sending at the key, and at_key is the suite for that. A file in checks that is in no list counts as not run.
# Nor is speed: its numbers are for a person, and at_once is the suite that is red when a key does not change the screen. What is not run is as bad as what is red.
.PHONY: test-all
# So many side by side: the suites wait for the screen most of the time and take little of the processor.
BESIDE ?= 8
NO_SUITES := hand house demo day through measure shader reader slower
test-all: ## test and the shader of ph: all that can be red, the fast checks first, and how many passed
	@cd "$$HERE" && mkdir -p tmp/checks && { for w in ph git; do command -v $$w > /dev/null || echo "!! $$w is not on this Mac"; done; python3 -c 'import PIL' || echo "!! python3 has no Pillow"; \
	if ! $(MAKE) --no-print-directory test JOBS=1 ONLY=fast; then echo "!! fast is red, so the long ones did not begin"; else \
	$(MAKE) --no-print-directory test JOBS=$(BESIDE) ONLY="$(filter-out fast $(TIMED),$(SUITES))" || echo "!! test is red"; \
	p="$$PH_SOURCE"; [ -n "$$p" ] || for f in "$$(dirname "$$(git rev-parse --path-format=absolute --git-common-dir)")"/../*/tools/shadercheck.py; do d="$${f%/tools/*}"; if grep -qs PH_NO_PHANTOM "$$f" && [ -x "$$d/tmp/venv/bin/python" ]; then p="$$d"; break; fi; done; s=$$(date +%s); \
	if grep -qs PH_NO_PHANTOM "$$p/tools/shadercheck.py" && [ -x "$$p/tmp/venv/bin/python" ]; then echo "the shader is that of $$p"; PH_SOURCE="$$p" "$$p/tmp/venv/bin/python" checks/shader.py > tmp/checks/shader.log 2>&1 && grep -q . tmp/checks/shader.log && r= || r=', RED'; echo "== shader $$(( $$(date +%s) - s )) s$$r"; [ -z "$$r" ] || grep -v '^ok' tmp/checks/shader.log; \
	else echo "!! the shader did not run, since it needs a checkout of ph with tmp/venv and a tools/shadercheck.py that starts no real phantom, beside this project or named by PH_SOURCE=FOLDER"; fi; \
	$(MAKE) --no-print-directory test JOBS=1 ONLY="$(TIMED)" || echo "!! what judges time is red"; fi; } 2>&1 | tee tmp/checks/all.txt; \
	awk -v left="$(words $(LEFT_OUT))" -v all="$(filter-out $(LEFT_OUT),$(sort $(SUITES) $(filter-out $(NO_SUITES) $(PIECED),$(notdir $(basename $(wildcard $(HERE)/checks/*.py)))))) shader" '/^== /{is[$$2] = /, RED$$/ ? 1 : 2} /^!! /{bad = 1} END{n = split(all, a, " "); for (i = 1; i <= n; i++) {k = is[a[i]] + 0; c[k]++; if (k < 2) w[k] = w[k] " " a[i]}; \
	printf "test-all: %d passed, %d failed%s, %d did not run%s%s\n", c[2], c[1], w[1], c[0], w[0], left ? ", " left " left out, since they judge time" : ""; exit bad || c[2] < n}' tmp/checks/all.txt
lint: ## clippy, ruff for the checks and shellcheck for bin, no warning allowed
	@for w in ruff shellcheck; do command -v $$w > /dev/null || { echo "make lint needs $$w, which is not on this Mac"; exit 1; }; done
	@cd "$$HERE" && ruff check --quiet --isolated --no-cache --select F,E9 checks docs
	@cd "$$HERE" && shellcheck bin/*
	@cargo clippy --release --quiet --manifest-path $(HERE)/Cargo.toml -- -D warnings
# For GitHub's Macs: whether keys got slower, by both commits in turns on one machine, in about half an hour. at_once, each_key and soon are those of this folder for both of them.
# GONE="a step;another" names what was taken away on purpose.
slower: ## whether a commit answers keys slower than another: make slower OLD=origin/main NEW=HEAD
	@cd "$$HERE" && SLOWER_GONE="$(GONE)" python3 checks/slower.py $(or $(OLD),origin/main) $(or $(NEW),HEAD) '[ -e deps ] || cp -R "$(HERE)/deps" . && $(MAKE) --no-print-directory setup build >&2 && export FLOOR_OF="$$PWD" FLOOR_TIMES=1 && { python3 "$(HERE)/checks/at_once.py"; python3 "$(HERE)/checks/each_key.py"; python3 "$(HERE)/checks/soon.py"; }'
speed: build ## from a key to the finished picture, on a calm Mac
	@python3 $(HERE)/checks/measure.py --brief
film: build ## draw the film of the README anew, without a window. It needs Pillow
	@python3 $(HERE)/docs/film.py
plugin: ## put the command ph work into ~/.ph/plugins/work, a copy of the program as make build made it
	@to="$${PH_DIR:-$$HOME/.ph}/plugins/work" && mkdir -p "$$to/bin" && cd "$$HERE" && install -m 755 bin/work "$$to/bin/" && install -d "$$to/target/release" && install -m 755 target/release/board "$$to/target/release/" && install -m 644 plugin/work/plugin.conf "$$to/" && echo "ph work is there: ph work help"
clean: ## what was built and tried
	@cd "$$HERE" && rm -rf target tmp/checks tmp/try tmp/film
