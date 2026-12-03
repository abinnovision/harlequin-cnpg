# Used by the app stack instead of a plain `yarn install --immutable`.
install:
	yarn install
	uv sync

install-immutable:
	yarn install --immutable
	uv sync --frozen
