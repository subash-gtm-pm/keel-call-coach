# Architecture

Keel turns a sales call into a battlecard the next rep can use. The book in this repository is a synthetic quarter at Halcyon Route, a fictional dispatch-software company. Northbind, Copperlane, and Millform are fictional competitors.

## What the loop is

Sales training leaks. A rep hears "too expensive," answers with a discount, and loses. Another rep answers with a payback line and a question, and wins. The winning sentence dies in the recording. Keel publishes that sentence, with the quote and the timestamp, into a versioned card.

The model is not allowed to invent the sentence. If the quote is not in the transcript at that timestamp, the item is dropped before a card or a score sees it.

## Components

```mermaid
flowchart LR
  subgraph ingest [Ingest]
    Gong[Gong JSON]
    VTT[Chorus VTT]
    SRT[SRT]
  end
  Redact[PII redaction]
  Prompt[Prompt]
  LLM[Provider]
  Gate[Grounding gate]
  Cluster[Embed and cluster]
  Cards[Battlecards]
  Coach[Scorecards]
  Notion[Notion upsert]
  Slack[Slack digest]
  Gong --> Redact
  VTT --> Redact
  SRT --> Redact
  Redact --> Prompt --> LLM --> Gate
  Gate --> Cluster --> Cards --> Notion
  Gate --> Coach
  Cards --> Slack
  Coach --> Slack
```

| Module | Job |
| --- | --- |
| `keel.synthetic` | Hand-written book and the gold labels. Export writes Gong, VTT, and SRT. |
| `keel.ingest` | Read those files back. Party email stays in the file and is not copied onto the transcript. |
| `keel.privacy` | Replace PII, then refuse the prompt if a pattern remains. |
| `keel.llm` | Mock heuristic, plus OpenAI, Anthropic, and Ollama HTTP bodies. |
| `keel.extract` | Keep an item only when the quote is a verbatim span and the timestamp sits on that utterance. |
| `keel.cluster` | Sentence-transformers when the local model imports, otherwise TF–IDF. HDBSCAN, then k-means. |
| `keel.coaching` | Talk ratio, questions, monologue, next step, rebuttal rubric. |
| `keel.battlecard` | Markdown cards. Proven lines are won calls only. Hash and diff against last week's baseline. |
| `keel.notion` | Create or update a page whose Key property equals the card id. |
| `keel.slack` | Weekly digest payload. Mock mode does not post. |
| `keel.evals` | Precision, recall, grounding, rubric MAE, and the gate. |
| `app/streamlit_app.py` | Workspace over `out/demo/state.json`. |

## Sequence

```mermaid
sequenceDiagram
  participant File as Gong or caption file
  participant Ingest
  participant Redact as Redactor
  participant Model as LLM provider
  participant Gate as Grounding gate
  participant Card as Battlecard
  participant Wiki as Notion
  File->>Ingest: transcript plus CRM outcome
  Ingest->>Redact: utterances and speaker roles
  Redact->>Model: redacted prompt only
  Model->>Gate: structured extraction
  Gate->>Card: grounded quotes
  Card->>Wiki: upsert by key when the hash changes
```

CRM outcome is read from the export (`deal.outcome` or the caption sidecar). The model is asked to leave `outcome.result` unknown unless the speakers say they are moving forward or passing. Win rates in the demo use the CRM field. The mock never copies that field into its extraction, which is why every call in the demo reports `llm_outcome=unknown`.

## Embeddings

`KEEL_EMBEDDER=auto` tries `sentence-transformers` and the model named by `KEEL_ST_MODEL` (default `sentence-transformers/all-MiniLM-L6-v2`). If the package or the weights are missing, it uses TF–IDF with a sales lexicon so `make demo` and CI stay offline. The lexicon path repeats a tag such as `lex_pricing` so short lines that share an idea can cluster without a neural model. Raw quotes on the cards are never rewritten by that step.

HDBSCAN runs when there are at least four objections. If it returns fewer than two clusters, k-means with a fixed seed is the fallback. Single lines stay in `noise`.

## Battlecard versioning

The body is hashed without the version line. A baseline in `data/battlecards/baseline/` is version 1. A different body becomes version 2 and a unified diff is stored. The next run with the same hash does not bump the version and the Notion mock returns `unchanged`.

## What is intentionally not here

There is no login, no database, and no hosted queue. The demo writes JSON under `out/`. A live Notion token and a live model key are optional and off by default.
