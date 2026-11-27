# Runbook

## Demo

From a checkout with Python 3.11+:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
make ui
```

The UI is on port 8741. `make demo` needs no API key. It rewrites `data/synthetic/` from the book, writes `out/demo/state.json`, and prints the scoreboard.

Docker:

```bash
docker compose up --build
```

The image runs the demo, then Streamlit on port 8741, with the embedder forced to TF–IDF so the image does not download model weights.

## CI failed

`python -m keel eval --gate` exits 1 when any of these miss the bar in `.env.example`:

| Check | Default bar |
| --- | --- |
| Objection precision | 0.85 |
| Objection recall | 0.80 |
| Emitted grounding | 1.0 |
| Rubric MAE | 0.50 |

Read `out/demo/summary.txt` and `out/demo/eval.json`. A recall miss names the quote. Do not delete the gold label to make the gate green. Fix the extractor or document a new known miss and, if you must move a bar, say why in the pull request.

Ruff failures: `ruff check src tests app` and `ruff format src tests app`.

## Switch the model

Set the variables and export them. Leave Notion and Slack on mock until you mean to write to a workspace.

```bash
export KEEL_LLM_PROVIDER=openai
export OPENAI_API_KEY=...
export OPENAI_MODEL=gpt-4o-mini
python -m keel demo
```

`anthropic` uses `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`. `ollama` uses `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`) and `OLLAMA_MODEL`. If the key is missing, the process raises `ProviderConfigError` and does not silently fall back in the middle of a live run. Set `KEEL_LLM_PROVIDER=mock` to go back.

The live providers send the same redacted prompt the mock sees. The response is parsed with the `LLMExtraction` schema. Items still pass through the grounding gate. A fluent paraphrase is dropped.

## Sentence-transformers

```bash
pip install -e ".[embeddings]"
export KEEL_EMBEDDER=sentence-transformers
export KEEL_ST_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

The first run downloads weights. CI and `make demo` on a machine without the package use TF–IDF. `KEEL_EMBEDDER=sentence-transformers` fails loudly if the package is missing, which is what you want in production. `auto` falls back.

## Notion

Create a database with properties:

| Property | Type |
| --- | --- |
| Name | title |
| Key | rich text |
| Version | number |
| Content hash | rich text |
| Kind | select (`objection`, `competitor`) |

```bash
export KEEL_NOTION_MODE=live
export NOTION_TOKEN=secret_...
export NOTION_DATABASE_ID=...
python -m keel demo
```

The mock store is `out/notion/store.json`. Delete that file to simulate an empty database. A second demo against the same file should report every key as `unchanged`.

The request body for a key is in `out/demo/notion.json` and on the Sync page.

## Slack

```bash
export KEEL_SLACK_MODE=live
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

Mock mode writes the payload to `out/demo/slack.json` and does not call the webhook.

## Roll back a card

Battlecard history is `out/battlecards/history.json`. The previous published text for a key is also the baseline file when the key has one (`data/battlecards/baseline/`). To republish the baseline, you would replace the generator output for that key and rerun. The demo does not delete Notion pages. A live rollback is a PATCH of the previous markdown, using the same Key, which the upsert already does when the hash changes.

## PII guard fired

`PIIGuardError` means the prompt still matched an email, phone, SSN-shaped id, card, IP, or street address. The model was not called. Inspect the utterance, extend `PATTERNS` in `keel/privacy/redact.py` if it is a shape you care about, and add a unit fixture. Do not disable the guard.

## Where the outputs are

| Path | Contents |
| --- | --- |
| `out/demo/state.json` | Full workspace state |
| `out/demo/summary.txt` | Printed scoreboard |
| `out/demo/eval.json` | Gate report |
| `out/demo/battlecards/` | Markdown |
| `out/demo/diffs/` | Unified diffs against baselines |
| `out/demo/notion.json` | API payloads |
| `out/demo/slack.json` | Digest |
| `out/notion/store.json` | Mock database |
