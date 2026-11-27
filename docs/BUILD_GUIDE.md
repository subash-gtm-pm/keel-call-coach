# Build guide

This is the order Keel was built, and why each piece is shaped the way it is. The commands assume you are at the repository root with Python 3.11 or newer.

The product question came first. Sales teams replay calls and still lose the same deals, because the sentence that worked never makes it back into the talk track. The software has to do four things a manager would trust: read the export they already have, refuse a quote it cannot point at, show which replies showed up on won deals, and write that card somewhere the next rep will see it. A notebook that prints a summary does not do that job, so the repo is a pipeline plus a workspace.

Halcyon Route, the buyers, and the competitors are fictional. The numbers in the README are measurements of this fixture, not a customer’s quarter.

## 1. Package, not a script

A single `demo.py` gets unreadable once ingest, redaction, and evals all exist. The layout is a `src/keel` package so `python -m keel` and pytest import the same code the UI imports.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

`pyproject.toml` holds the runtime deps (pydantic, httpx, numpy, scikit-learn, pandas, streamlit) and a dev extra for pytest and ruff. `sentence-transformers` is an optional extra. CI and a laptop without the weights still have to run, so the neural embedder cannot be required for `make demo`.

## 2. The contract before the model

`src/keel/models.py` is the agreement every stage shares. A transcript has timed utterances and a CRM outcome. An LLM extraction has objections, competitor mentions, pricing pushback, rebuttals, and an outcome, and every evidence row has a quote, a timestamp, and a speaker. The demo state the UI reads is the same schema written to `out/demo/state.json`.

Pydantic is the structured-output check. A live response that does not match `LLMExtraction` fails closed. Unknown categories are not silently invented by the mock; the gold file is allowed to use `change_management` because that is a human label, not a model enum.

## 3. Write the book once

The calls live in `src/keel/synthetic/corpus.py` as turns with start and end times. Gold objections are indexes into those turns. If you edit a sentence, the label still points at the turn, and a test checks that a labeled turn is a buyer turn.

Export is a separate step so the adapters are tested on files, not on the Python objects that created them.

```bash
python -m keel export
```

That writes:

- `data/synthetic/gong/hl-001.json` through `hl-004.json`, in the shape of a Gong call transcript (parties, millisecond sentences, deal outcome).
- Chorus WebVTT plus a `.meta.json` sidecar for `hl-005` through `hl-008`. `hl-008` uses `Speaker 1` and `Speaker 2` so diarization labels are a real path, not only names in the cue.
- SRT plus a sidecar for `hl-009` through `hl-012`.
- `data/evals/gold.json`.

Gong party emails are in the file (`@halcyonroute.example`, `@buyer.example`) and are dropped by the loader. A test fails if `@` survives onto the transcript model. The prompt builder never receives a field it could leak by accident.

Why three formats: those are the exports a GTM team actually drops on a desk. One happy-path JSON demo would not show the adapter boundary.

## 4. Redact, then build the prompt

`keel/privacy/redact.py` runs before `render_prompt`. The patterns cover email, US-style phone, SSN-shaped `ddd-dd-dddd`, a 4-4-4-4 card, IPv4, and a street address. `hl-005` contains all six, using documentation-style values (`.example`, a test PAN, TEST-NET IP `203.0.113.10`).

`assert_no_pii` scans the finished prompt and raises `PIIGuardError` if any pattern remains. The provider is not called. Speaker names stay, because a coach who cannot tell Maya from Alex cannot write a scorecard. That tradeoff is explicit: this is not a full anonymizer.

```bash
python -m pytest tests/test_keel.py::test_redaction_replaces_every_kind_and_blocks_the_prompt -q
```

## 5. A mock that copies lines, plus real providers

The offline model is `keel/llm/mock.py`. It only emits a quote by copying an utterance. Prospect turns are classified with ordered, specific patterns. A bare competitor name becomes a mention, not an objection. The sentence "why I took this call" is treated as a buying signal: Northbind’s renewal being expensive is why the buyer showed up, not a pushback on Halcyon Route.

Recorded hallucinations in `data/fixtures/llm/hallucinations.json` are appended after the heuristic. They exist so the gate has something to reject. Without them, grounding would be 1.0 because the heuristic cannot invent text, and the gate would never be exercised.

Live providers are HTTP, not a heavy SDK:

- OpenAI `POST /v1/chat/completions` with `response_format.json_schema` strict.
- Anthropic `POST /v1/messages` with a tool named `record_call_extraction`.
- Ollama `POST /api/chat` with the same JSON schema as `format`.

`tighten_schema` sets `additionalProperties: false`, which strict mode wants. Tests build the bodies and parse a sample payload. They do not call the network. `KEEL_LLM_PROVIDER=openai` with an empty key raises `ProviderConfigError`.

The system prompt tells the model to copy spans and to leave deal outcome unknown. Win rate must not be a label the model saw.

## 6. Grounding

`locate_quote` normalizes case and punctuation and requires the quote to be a substring of one utterance, at least 12 normalized characters, with the timestamp inside that utterance plus or minus five seconds. A paraphrase fails. A real sentence with timestamp 9000 fails. The speaker on a kept item is replaced with the diarized speaker of the matching utterance.

Rebuttals whose objection quote did not survive are dropped with a different reason, so they are not counted as ungrounded hallucinations.

```bash
python -m pytest tests/test_keel.py::test_paraphrase_and_bad_timestamp_are_rejected -q
```

## 7. Coaching math, then the rubric

Talk ratio, question marks, monologue length, and next-step language are counts. They do not need a model. The next-step detector looks for four phrases that were written into the book on purpose ("I will send", "that is the next step", "we can review it", "on the kickoff"). Alex’s "I will talk through it" does not match. That is a product choice: a vague offer to talk later is not a next step.

The rubric scores the rebuttal technique. Proof plus a question is 5. A discount caps the score at 2 even if the same breath contains "payback". The calibration file was written as human judgments, and the scorer does not read it during a call. One case disagrees by a point, so MAE is 0.1 instead of a fake zero.

Maya’s Quarry call (`hl-009`) scores 5 and the CRM outcome is lost. The lift is not allowed to be a perfect 100 points. High-handling closed deals are 6 won and 1 lost. Low-handling closed deals are 0 won and 4 lost.

## 8. Clustering

Short objection lines do not form stable clusters from raw TF–IDF alone, and a 12-call book should not pretend to need a GPU. `KEEL_EMBEDDER=auto` prefers a local MiniLM model when `sentence-transformers` imports and the weights load. Otherwise it appends a repeated lexicon tag (`lex_pricing`, `lex_northbind`, …) and vectorizes with TF–IDF. The tag is only for geometry. The quote stored on the card is the original sentence.

HDBSCAN (`min_cluster_size=2`, `copy=True`) runs first. On this book it returns four clusters and two noise points (the single integration line and the single implementation line). It also puts "until next quarter" in the same cluster as "take a quarter we do not have". That error is shown in the UI. Forcing the labels to match categories would make the chart a copy of the extractor, which is not a clusterer.

```bash
python -m pytest tests/test_keel.py::test_pricing_quotes_cluster_together -q
```

## 9. Cards that can be diffed

`keel/battlecard/generator.py` renders markdown. "Proven rebuttal" filters to CRM `won`. Millform and Copperlane have no won-call proof, so those cards say so. The Northbind warehouse mention is suppressed at publish time and still counted in mention precision.

The body is hashed. `data/battlecards/baseline/` is last week’s shorter card (version 1). A new body becomes version 2 and `difflib` writes a unified diff. The second `build_state` against the same `out/` directory sees the same hash, leaves the version, and the Notion mock returns `unchanged` for every key.

Notion’s official shape is `POST /v1/pages` and `POST /v1/databases/{id}/query` filtered on the Key rich-text property. The mock implements the same idempotency rule in `out/notion/store.json`. Live mode is `LiveNotion` and stays off unless `KEEL_NOTION_MODE=live` and both the token and the database id are set.

Slack is a `{"text": ...}` webhook body. The week ending is the last call date in the book (2026-11-19), not `now()`, so the digest does not change every time you run it.

## 10. The gate

`keel/evals/runner.py` compares published objections to gold. `python -m keel eval --gate` is what CI runs. Thresholds live in the environment so a team can tighten them without editing the scorer. The current book clears 0.85 precision, 0.80 recall, emitted grounding 1.0, and rubric MAE 0.50, with room to spare on precision and none on the known recall miss. See `docs/evals.md` for the fractions.

```bash
python -m keel eval --gate
```

## 11. The workspace

Streamlit reads `out/demo/state.json`. It does not recompute clusters on every click. The sidebar button calls `build_state` when you want a fresh run. Pages are Book, Calls, Themes, Battlecards, Coaching, Sync, and Evals. Query params `page`, `call`, and `card` deep-link a review.

```bash
make demo
make ui
```

Open `http://127.0.0.1:8741/?page=Calls&call=hl-005` for the redaction call, `?page=Battlecards&card=objection:pricing` for the versioned card, and `?page=Evals` for the gate.

## 12. CI and the image

`.github/workflows/ci.yml` installs the package, runs ruff, pytest, and the eval gate with `KEEL_EMBEDDER=tfidf`. The Docker image does the same embedder so a build does not download MiniLM. `docker compose up --build` is the "hand this to someone" path.

```bash
make ci
```

## What I would do next

Listed in the README roadmap. The short version: the buying-signal rule and the warehouse suppression are hand rules, the change-management miss needs a real cue or a better model, and a live provider should be scored on this same gold file before anyone quotes a new precision number.
