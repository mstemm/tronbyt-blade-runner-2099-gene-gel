# Build the release zip locally. It is the same file the release workflow
# (.github/workflows/release.yml) attaches to a GitHub release: the workflow
# runs `make dist` too.
#
#   make dist                  # zip of HEAD, named after its tag (or short hash)
#   make dist REF=v1.0.0       # zip of a tag or any other commit
#   make clean                 # remove dist/
#
# The files sit at the top level of the zip, with no enclosing folder.
#
# The zip is built from the files as committed at REF, not from the working
# tree, and it is reproducible: file times are the commit time (UTC), modes
# are fixed, entries are in a fixed order and no owner ids are stored, so the
# same commit always gives the same zip.

APP   := gene_gel
FILES := LICENSE README.md gene_gel.star manifest.yaml preview.gif
REF   ?= HEAD
TAG   ?= $(shell git describe --tags --exact-match $(REF) 2>/dev/null || git rev-parse --short $(REF))
ZIP   := dist/$(APP)-$(TAG).zip
STAGE := dist/.stage

.PHONY: dist clean

dist:
	@changed=$$(git status --porcelain -- $(FILES) | cut -c4- | xargs); \
	if [ "$(REF)" = HEAD ] && [ -n "$$changed" ]; then \
		echo "warning: uncommitted changes to $$changed are not in the zip; it is built from HEAD" >&2; \
	fi
	rm -rf dist/.stage dist/$(APP)-$(TAG).zip
	mkdir -p $(STAGE)
	git archive --format=tar $(REF) $(FILES) | tar -x -C $(STAGE)
	stamp=$$(TZ=UTC git log -1 --format=%cd --date=format-local:%Y%m%d%H%M.%S $(REF)) && \
		chmod 644 $(addprefix $(STAGE)/,$(FILES)) && \
		TZ=UTC touch -t $$stamp $(addprefix $(STAGE)/,$(FILES))
	cd $(STAGE) && TZ=UTC zip -X -q ../$(notdir $(ZIP)) $(FILES)
	rm -rf dist/.stage
	@echo "Built $(ZIP)"

clean:
	rm -rf dist
