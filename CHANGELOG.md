# Changelog

## 0.1.0

First public slice of Keel.

- Ingest Gong call-transcript JSON, Chorus WebVTT, and generic SRT, with speaker roles from party affiliation or a sidecar.
- Redact email, phone, SSN-shaped ids, card numbers, IP addresses, and street addresses before any model prompt.
- Mock extractor with recorded ungrounded fixtures, plus OpenAI, Anthropic, and Ollama request builders.
- Grounding gate: a quote must be a verbatim span at the cited timestamp.
- TF–IDF fallback and a sentence-transformers embedder, clustered with HDBSCAN and a k-means fallback.
- Versioned battlecards, baseline diffs, idempotent Notion upserts by key, Slack digest payload.
- Rep scorecards and a calibration set for the rebuttal rubric.
- Labeled synthetic Halcyon Route book, precision/recall/grounding gate, Streamlit workspace, Docker, and GitHub Actions.
