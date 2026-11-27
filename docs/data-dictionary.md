# Data dictionary

Synthetic throughout. Halcyon Route is fictional. Do not treat a field as a fact about a real company.

## Call (`Transcript` / `CallView`)

| Field | Meaning |
| --- | --- |
| `call_id` | Stable id, `hl-001` through `hl-012`. |
| `source` | `gong`, `chorus`, or `srt`. |
| `started_at` | ISO-8601 start. Used for the weekly buckets. |
| `rep_name`, `prospect_name`, `prospect_company` | Speakers and the buyer account. |
| `outcome` | CRM outcome: `won`, `lost`, `open`, `advanced`, or `stalled`. Source of truth for win rate. |
| `amount` | CRM amount on the fixture. Not used as a model feature. |
| `utterances[].role` | `rep` or `prospect`, from Gong affiliation or the caption sidecar. |
| `utterances[].start_sec` | Seconds from the start of the call. Gong files store milliseconds and the loader divides by 1000. |
| `utterances[].text` | In the workspace, this is the redacted text. |
| `redactions[]` | Original synthetic span, replacement, and the kinds removed (`email`, `phone`, `ssn`, `card`, `ip`, `address`). |
| `llm_outcome` | What the model said about the result. The mock always says `unknown`. |
| `pii_clear` | True after `assert_no_pii` passed on the prompt. |
| `prompt_sha256` | Hash of the redacted prompt. The prompt itself is not stored. |

## Extraction, after the gate

Every published row has `verbatim_quote`, `timestamp_sec`, and `speaker`.

| Object | Extra fields |
| --- | --- |
| Objection | `category`: pricing, competitor, timing, authority, security, integration, implementation, trust, or other. Gold may also use `change_management`, which the mock does not emit. |
| Competitor mention | `competitor`, `sentiment`, `suppressed_reason`. `facility_name_collision` means the Northbind warehouse line is kept in the eval and kept off the card. |
| Pricing pushback | `stance`: `too_expensive`, `budget_cap`, `cheaper_alternative`, `discount_ask`. Derived from pricing objections that survived the gate. |
| Rebuttal | `objection_quote`, `technique`, `rubric_score` from 1 to 5, `latency_sec`, CRM `outcome`. |
| Rejected item | `kind`, `reason`. Grounding reasons are `empty quote`, `missing timestamp`, `quote too short to be evidence`, `timestamp not aligned to quote`, and `quote not found in transcript`. |

## Clusters

| Field | Meaning |
| --- | --- |
| `method` | `hdbscan`, `kmeans`, `singleton`, or `none`. |
| `embedder` | `tfidf` or `sentence-transformers`. |
| `label` | Majority objection category in the cluster. A second cluster with the same majority gets a numeric suffix. |
| `closed_win_rate` | Unique calls in the cluster with CRM `won` or `lost`. Stalled calls are outside the denominator. |
| `noise` | Objections HDBSCAN did not place. They still appear in the weekly chart as `unclustered`. |

## Battlecard

| Field | Meaning |
| --- | --- |
| `key` | `objection:{category}` or `competitor:{name}`. Notion idempotency key. |
| `version` | Increments when the body hash changes. Baselines ship as version 1. |
| `content_hash` | SHA-256 of the body, excluding the version header. |
| `proven` | Rebuttal quotes from calls with CRM outcome `won`, highest rubric first, at most three. |
| `cautionary` | Rebuttal quotes from lost calls. |
| `markdown` | The page body. Quotes are copied, not paraphrased. |

## Scorecard

| Field | Meaning |
| --- | --- |
| `talk_ratio_rep` | Rep speaking time divided by rep plus buyer speaking time. Gaps between turns are not counted. |
| `questions_asked` | Question marks in rep turns. |
| `longest_monologue_sec` | Longest stretch of consecutive rep audio, including a single long turn. |
| `next_step_set` | True when a rep turn matches "I will send", "that is the next step", "we can review it", or "on the kickoff". |
| `handling_score` | Mean rubric score of published objections on the call. |
| Handling lift | Closed-won rate where handling is at least 4, minus closed-won rate where handling is at most 2. |

## Rubric

| Score | What it means in this book |
| --- | --- |
| 1 | No rebuttal. |
| 2 | Acknowledge only, a module tour, or a discount. A discount caps the score at 2 even if the same sentence has proof. |
| 3 | A question with no proof. |
| 4 | ROI, customer, security, timeline, or pilot proof. |
| 5 | One of those proofs plus a question mark. |

The calibration file is `data/evals/rubric_calibration.json`. One case ("payback, then a discount") is labeled 3 by hand and scored 2 by the cap. That is why MAE is 0.100 on 10 lines, not zero.

## Eval report

| Field | Meaning |
| --- | --- |
| Objection precision / recall | One-to-one match on call id, category, and normalized quote against `gold_objections()`. |
| Mention precision / recall | Same idea for competitor name plus quote. The warehouse line is a false positive. |
| Pre-gate grounding | Share of raw model items whose quote was found at the timestamp. Includes the recorded hallucinations. |
| Emitted grounding | Share of published objections, mentions, rebuttals, and pricing pushback that still locate in the transcript. The gate wants this at 1. |
| `gate_pass` | Precision, recall, emitted grounding, and rubric MAE against the thresholds in the environment. |

## Notion request

`POST https://api.notion.com/v1/pages` with `parent.database_id` and properties `Name`, `Key`, `Version`, `Content hash`, and `Kind`. A later run with the same hash is `PATCH` only when the hash differs; the mock returns `unchanged` and does not mint a page id.

## Slack payload

`{"text": "..."}` for an incoming webhook. `week_ending` is the latest call date in the book, not the wall clock, so the digest stays stable.
