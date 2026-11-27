# Security

## Reporting

Email the maintainer listed on the repository, or open a private advisory if the host supports one. Please do not file a public issue that includes a live API key, a real transcript, or a working bypass of the PII guard.

## What this project does with data

The committed corpus is synthetic. Party emails in the Gong fixtures use `.example` hosts and are dropped at ingest. Utterance PII (email, phone, SSN-shaped ids, card numbers, IP addresses, street addresses) is replaced with tokens before a prompt is built. `assert_no_pii` refuses the model call if a pattern is still present.

That guard is a regex screen, not a guarantee that every personal fact is gone. Do not point Keel at real recordings until you have reviewed the redaction output for your own data.

## Keys

`KEEL_LLM_PROVIDER` defaults to `mock`. Notion and Slack default to `mock`. Live mode reads `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `NOTION_TOKEN`, and `SLACK_WEBHOOK_URL` from the environment. Do not commit `.env`. `.env.example` has empty values.

## Dependencies

Runtime dependencies are pinned loosely in `pyproject.toml`. Review updates to `httpx`, `pydantic`, `scikit-learn`, and `streamlit` before deploying a live provider.

## No production tenant

This repository does not ship a hosted multi-tenant service. The Docker image runs the synthetic demo.
