# Evals

The gate scores the offline mock against a hand-labeled synthetic book. It does not score a live model. Running OpenAI or Anthropic on this book is a separate experiment and those numbers are not in the README.

## What is labeled

`src/keel/synthetic/corpus.py` is the labeling source.

- An objection label is a turn index plus a category. The quote is the turn text, so the label cannot drift from the words.
- A competitor mention is every whole-word hit of Northbind, Copperlane, or Millform, after the phrase "Northbind warehouse" is removed. That phrase is a facility, not the vendor. The removal lives only in the gold function. The extractor does not import the corpus.
- `data/evals/gold.json` is the export of those labels. `make demo` rewrites it. A test fails if the file drifts from the book.
- `data/evals/rubric_calibration.json` is a separate human score for ten rebuttal strings.
- `data/fixtures/llm/hallucinations.json` is a recorded model fixture: three objections and one rebuttal that are not in any transcript.

## How a match works

Predicted and gold objections match one-to-one when the call id, the category, and the normalized quote are equal. Normalization lowercases and strips punctuation. Timestamps are not part of the match key because a grounded item already had to sit on the utterance. They are part of the grounding check.

Mention match uses call id, competitor name, and normalized quote.

## Metrics

| Metric | Definition | This book, mock provider, TF–IDF not involved |
| --- | --- | --- |
| Objection precision | tp / (tp + fp) | 14/14 = 1.000 |
| Objection recall | tp / (tp + fn) | 14/15 = 0.933 |
| Objection F1 | harmonic mean | 0.966 |
| Mention precision | | 8/9 = 0.889 |
| Mention recall | | 8/8 = 1.000 |
| Pre-gate grounding | raw items whose quote locates at the timestamp | 48/52 = 0.923 |
| Emitted grounding | published items that still locate | 1.000 |
| Rubric MAE | mean absolute error vs the calibration file | 0.100 on 10 lines |
| Ungrounded rejected | grounding failures, not "objection not published" | 4 |

The 15th gold objection is Morgan Ellis on `hl-004`: "The dispatch leads will hate a new screen in the middle of peak season." The mock has no cue for that change-management wording. It is a recall miss on purpose.

The mention false positive is Reese Dalton on `hl-006`: "The Northbind warehouse opens in March, which is unrelated to software." The extractor flags the token. Battlecards suppress `facility_name_collision`, so the card does not teach reps that a warehouse is a competitor. The eval still counts the raw hit.

The four rejected fixtures are the recorded hallucinations. Their quotes are not in the transcript. Emitted grounding stays 1 because they never publish.

"Northbind renewal is too expensive, which is why I took this call" is incumbent pain stated as the reason for the meeting. The mock treats "why I took this call" as a buying signal and does not publish an objection. It still publishes the Northbind mention. Gold agrees. It is a true negative, not a precision win hidden in the denominator.

## Rubric

The scorer does not read the calibration file while scoring calls. Eval loads the file afterward. Nine cases match. "Teams see payback in two quarters, but I can also come down ten percent if that helps" is human 3 and rubric 2, because any discount caps the score. MAE is 1/10 = 0.100.

## Gate

`python -m keel eval --gate` exits 1 if:

- objection precision < `KEEL_EVAL_MIN_PRECISION` (0.85)
- objection recall < `KEEL_EVAL_MIN_RECALL` (0.80)
- emitted grounding < `KEEL_EVAL_MIN_GROUNDING` (1.0)
- rubric MAE > `KEEL_EVAL_MAX_RUBRIC_MAE` (0.50)

GitHub Actions runs this with `KEEL_EMBEDDER=tfidf`. Precision and recall do not depend on the embedder. Cluster labels are not a gate. HDBSCAN on this book puts the four pricing lines together and also puts "next quarter" beside "a quarter we do not have". That mix is reported in the UI and is not squeezed out to make a chart look clean.

## Adding a label

1. Add the turn to the call in `corpus.py`.
2. If it is an objection, add `(index, category)` to `objection_labels`. If the category is new, say so in this file.
3. Run `python -m keel export` and `python -m keel eval --gate`.
4. If recall drops, either teach the mock a general cue or record the miss here. Do not delete the label because the mock missed it.

## What this does not prove

It does not prove a live LLM's precision. It proves the gate, the gold wiring, and the offline extractor. Point a live provider at the same files and the gate will score that provider only after you decide the gold still describes the book, which it does, because gold is the book rather than a recording of one model's output.
