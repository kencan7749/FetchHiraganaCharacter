# get-hiragana-from-wikionary

Download Hiragana glyph images from Wiktionary using a Hiragana input string.

## Setup

```bash
uv venv
source .venv/bin/activate
uv sync
```

## CLI

```bash
get-hiragana-from-wikionary あいう -o outputs/
```

The command saves each Hiragana glyph image into `outputs/` and prints the
character-to-file mapping.

## Development

```bash
ruff check .
ruff format .
mypy .
pytest
```

All commands assume the virtual environment is active.
