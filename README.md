# Keel

![Python](https://img.shields.io/badge/python-3.11%2B-1b2420)
![CI](https://img.shields.io/badge/CI-ruff%20%C2%B7%20pytest%20%C2%B7%20eval%20gate-1e6b52)
![License](https://img.shields.io/badge/license-MIT-c24c2c)

Keel is a call coach for a sales team that keeps relearning the same four objections. It reads a Gong or caption export, strips personal data, keeps only objections it can quote, and writes the rebuttals from won deals back into a battlecard.

The book in this repo is fiction. **Halcyon Route** sells dispatch software. **Northbind**, **Copperlane**, and **Millform** are not real competitors. Nothing here is a customer transcript or a market statistic.

Built by Subash S as a GTM / AI engineering portfolio project.

## The leak

A rep hears “too expensive,” offers ten percent off, and loses Bramble Foods. Another rep puts a two-quarter payback line on the table, asks which number the VP already watches, and wins Brightpath. The winning sentence stays in the recording. Next week a new rep discounts again.

Keel is the loop that puts the won-call sentence on the card, with the quote and the timestamp, and refuses a sentence the model made up.

## Results at a glance

From `make demo` on the 12-call synthetic book, mock provider, no API key. Cluster geometry used TF–IDF because sentence-transformers was not installed. Precision and recall do not depend on the embedder.

| Measurement | Result |
| --- | --- |
| Calls | 12 (6 won, 5 lost, 1 stalled) |
| Closed win rate | 6/11 = 54.5% |
| Objections published | 14 |
| Objection precision | 14/14 = 1.000 |
| Objection recall | 14/15 = 0.933 |
| Objection F1 | 0.966 |
| Competitor-mention precision | 8/9 = 0.889 |
| Competitor-mention recall | 8/8 = 1.000 |
| Pre-gate grounding | 48/52 = 0.923 |
| Emitted grounding | 1.000 |
| Ungrounded items rejected | 4 |
| Rubric MAE | 0.100 on 10 calibration lines |
| Handling ≥ 4, closed win rate | 6/7 = 85.7% |
| Handling ≤ 2, closed win rate | 0/4 = 0.0% |
| Handling lift | 6/7 − 0/4 = 85.7 points |
| Pricing objections, closed win rate | 1/4 = 25.0% |
| Battlecards | 10, of which 2 diff against last week’s baseline |
| Notion mock, first run | 10 created |
| Notion mock, second run | 10 unchanged |
| HDBSCAN | 4 clusters, 2 unclustered lines |

The lift is a description of this fixture, not a causal estimate and not a live sales result. One high-scoring call still loses (`hl-009`, Quarry Retail, handling 5, CRM lost). The recall miss is real: “The dispatch leads will hate a new screen in the middle of peak season” is labeled and not extracted. Details in [docs/evals.md](docs/evals.md).

## Architecture

```mermaid
flowchart LR
  Gong[Gong JSON] --> Redact[PII redaction]
  VTT[Chorus VTT] --> Redact
  SRT[SRT] --> Redact
  Redact --> Model[LLM provider]
  Model --> Gate[Grounding gate]
  Gate --> Cluster[Embed and cluster]
  Cluster --> Cards[Battlecards]
  Gate --> Coach[Scorecards]
  Cards --> Notion[Notion upsert by key]
  Cards --> Slack[Weekly digest]
  Coach --> Slack
```

```mermaid
sequenceDiagram
  participant File as Export file
  participant Keel
  participant Model as Provider
  participant Wiki as Notion
  File->>Keel: transcript and CRM outcome
  Keel->>Keel: redact PII
  Keel->>Model: redacted prompt only
  Model->>Keel: structured quotes
  Keel->>Keel: drop anything not verbatim at that timestamp
  Keel->>Wiki: create or update the card when the hash changes
```

More detail in [docs/architecture.md](docs/architecture.md). Field definitions in [docs/data-dictionary.md](docs/data-dictionary.md).

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make demo
make ui
```

[Keel workspace](http://127.0.0.1:8741) after `make ui`. Useful deep links:

- [Redaction on the security call](http://127.0.0.1:8741/?page=Calls&call=hl-005)
- [Pricing battlecard](http://127.0.0.1:8741/?page=Battlecards&card=objection:pricing)
- [Eval gate](http://127.0.0.1:8741/?page=Evals)

`make demo` prints the scoreboard and writes `out/demo/`. `make ci` runs ruff, pytest, and `python -m keel eval --gate`.

Docker, still offline:

```bash
docker compose up --build
```

## Configuration

Copy `.env.example` to `.env`. Defaults run the demo with no secrets.

| Variable | Default | What it does |
| --- | --- | --- |
| `KEEL_LLM_PROVIDER` | `mock` | `mock`, `openai`, `anthropic`, or `ollama` |
| `KEEL_EMBEDDER` | `auto` | Try a local sentence-transformers model, else TF–IDF |
| `KEEL_ST_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Used when the embedder is the neural one |
| `KEEL_CLUSTER_METHOD` | `auto` | `auto`, `hdbscan`, or `kmeans` |
| `KEEL_NOTION_MODE` | `mock` | `mock` or `live` |
| `NOTION_TOKEN` | empty | Official API token for live mode |
| `NOTION_DATABASE_ID` | empty | Battlecards database |
| `NOTION_VERSION` | `2022-06-28` | Notion-Version header |
| `KEEL_SLACK_MODE` | `mock` | `mock` or `live` |
| `SLACK_WEBHOOK_URL` | empty | Incoming webhook |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | empty / `gpt-4o-mini` | Live OpenAI |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | empty / `claude-sonnet-4-5` | Live Anthropic |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `http://127.0.0.1:11434` / `llama3.1` | Local Ollama |
| `KEEL_EVAL_MIN_PRECISION` | `0.85` | Gate |
| `KEEL_EVAL_MIN_RECALL` | `0.80` | Gate |
| `KEEL_EVAL_MIN_GROUNDING` | `1.0` | Gate on published items |
| `KEEL_EVAL_MAX_RUBRIC_MAE` | `0.50` | Gate |
| `KEEL_ROOT` / `KEEL_OUT_DIR` | repo / `out/` | Path overrides |

`pip install -e ".[embeddings]"` adds sentence-transformers. Set `KEEL_EMBEDDER=sentence-transformers` to require it. `auto` falls back and says so in the demo output.

Live calls still pass the grounding gate. A paraphrase is dropped even if the model is fluent. See [docs/runbook.md](docs/runbook.md).

## Project tree

```
app/streamlit_app.py          workspace
src/keel/                     pipeline
  synthetic/                  book, gold labels, Gong/VTT/SRT export
  ingest/                     Gong JSON and caption parsers
  privacy/redact.py           PII patterns and the pre-model guard
  llm/                        mock, prompts, OpenAI, Anthropic, Ollama
  extract/grounding.py        verbatim quote + timestamp gate
  cluster/engine.py           MiniLM or TF–IDF, HDBSCAN, k-means
  coaching/scorecard.py       talk ratio, questions, monologue, rubric
  battlecard/generator.py     versioned cards and diffs
  notion/sync.py              idempotent upsert by key
  slack/digest.py             weekly payload
  evals/runner.py             precision, recall, gate
  pipeline.py                 demo assembly
data/synthetic/               exported fixtures, all marked synthetic
data/evals/                   gold.json and rubric calibration
data/fixtures/llm/            recorded ungrounded items
data/battlecards/baseline/    last week's cards, for the diff
docs/                         architecture, dictionary, runbook, evals, build guide
tests/test_keel.py
.github/workflows/ci.yml
Dockerfile  docker-compose.yml  Makefile
```

## Tests

```bash
make test
```

The suite covers redaction, paraphrase rejection, Gong/VTT/SRT round trip, the eval gate and the known miss, scorecard ranges, won-only proof on cards, Notion idempotency, pricing clustering, provider payloads, and the sentence-transformers preference when the library is present.

## Troubleshooting and FAQ

**Do I need an API key?** No. `make demo` and CI use the mock.

**Are these real calls?** No. Every file under `data/synthetic/` carries the synthetic banner. Do not cite the win rates as a market result.

**Why is recall 14/15 and not 1?** The mock has no cue for change-management wording. The missed line is on `hl-004`. Deleting the gold label would be cheating. The miss is listed on the Evals page.

**Why is mention precision 8/9?** “The Northbind warehouse opens in March” is a facility, not the vendor. Raw extraction flags the word. Battlecards suppress it. The eval still counts it.

**Why did HDBSCAN mix “next quarter” with “a quarter we do not have”?** They share the word. The UI shows that mix and the two unclustered singleton lines. Cluster labels are not part of the CI gate.

**The PII guard raised.** The prompt still matched a pattern. The model was not called. See [docs/runbook.md](docs/runbook.md).

**Notion created 10 pages and I expected updates.** The second run is unchanged when the content hash matches. Delete `out/notion/store.json` to simulate an empty database.

**`sentence-transformers` failed to import.** Install the `embeddings` extra, or leave `KEEL_EMBEDDER=auto`.

**I want a real Gong file.** The loader expects `callId`, `parties` with `speakerId` and `affiliation`, and `transcript[].sentences[]` in milliseconds, plus `metaData.deal.outcome`. Do not commit a real recording.

## Roadmap

- Replace the buying-signal phrase and the warehouse suppression with a classifier, and keep both errors visible in the eval until that ships.
- Add a cue, or a live model, for change-management objections, and publish the new precision only after the same gold file scores it.
- Persist the TF–IDF vocabulary across weeks so cluster ids survive a new call landing in the book.
- Score a live provider on this gold file before anyone replaces the mock numbers in the table above.

## Docs

| Doc | Contents |
| --- | --- |
| [docs/BUILD_GUIDE.md](docs/BUILD_GUIDE.md) | Why each piece exists, in the order it was built, with commands |
| [docs/architecture.md](docs/architecture.md) | Modules and diagrams |
| [docs/data-dictionary.md](docs/data-dictionary.md) | Fields |
| [docs/evals.md](docs/evals.md) | Metrics, known errors, the gate |
| [docs/runbook.md](docs/runbook.md) | Demo, CI, live providers, Notion, rollback |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to change a fixture |
| [SECURITY.md](SECURITY.md) | Keys, PII, reporting |
| [CHANGELOG.md](CHANGELOG.md) | 0.1.0 |

## What a résumé can say

These are claims the repository actually demonstrates. They are not claims about a production tenant.

- Built Keel, an offline call-coaching pipeline that ingests Gong JSON and Chorus/SRT, redacts emails, phones, SSN-shaped ids, card numbers, IPs, and street addresses before the model call, and drops extractions that are not a verbatim quote at the cited timestamp (4 recorded hallucinations rejected; emitted grounding 1.000).
- Published versioned battlecards whose proven rebuttals are quotes from won calls only, with unified diffs against the previous card, and idempotent Notion upserts keyed by battlecard id (10 pages created, second run unchanged) plus a Slack digest payload.
- Measured objection extraction on a 15-label synthetic fixture set at precision 1.000 and recall 0.933 (14/15), with CI enforcing precision, recall, emitted grounding, and rubric MAE (0.100 on 10 calibration lines).

## License

[MIT](LICENSE). Copyright 2026 Subash S.
