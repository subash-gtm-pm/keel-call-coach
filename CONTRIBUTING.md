# Contributing

Keel is a portfolio project. Issues and pull requests are welcome when they keep the product honest: synthetic data stays labeled, quotes stay grounded, and the eval gate still means something.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
make test
```

## What to change

- Add a labeled call in `src/keel/synthetic/corpus.py`, then run `python -m keel export` so the Gong, VTT, and SRT fixtures match the book.
- If you change the extractor, update the eval notes in `docs/evals.md` when a known miss moves. Do not edit gold labels to hide a regression.
- Proven battlecard lines have to come from calls whose CRM outcome is `won`.
- Do not commit `.env`, API keys, or transcripts of real people.

## Checks

`make ci` runs ruff, pytest, and `python -m keel eval --gate`. GitHub Actions runs the same steps.

## Pull requests

Describe the behavior change, the fixture you added or touched, and the eval numbers before and after if extraction changed.
