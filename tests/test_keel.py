"""Keel pipeline, fixtures, and gates."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from keel.config import Settings
from keel.extract.grounding import locate_quote
from keel.ingest.captions import load_path
from keel.llm.providers import (
    ProviderConfigError,
    anthropic_body,
    openai_body,
    parse_openai,
    tighten_schema,
)
from keel.models import Battlecard, LLMExtraction, Transcript, Utterance
from keel.notion.sync import MockNotion, create_request, query_request
from keel.pipeline import build_state
from keel.privacy.redact import PIIGuardError, assert_no_pii, redact_text
from keel.synthetic.export import export_corpus

ROOT = Path(__file__).resolve().parents[1]
PII = (
    "avery.cole@marrowfinch.example",
    "555-0199",
    "219-09-1847",
    "4111 1111 1111 1111",
    "203.0.113.10",
    "400 Market Street",
)


def _settings(tmp_path: Path) -> Settings:
    settings = Settings.from_env(ROOT)
    settings.out_dir = tmp_path / "out"
    settings.llm_provider = "mock"
    settings.embedder = "tfidf"
    settings.notion_mode = "mock"
    settings.slack_mode = "mock"
    settings.cluster_method = "auto"
    return settings


def test_redaction_replaces_every_kind_and_blocks_the_prompt():
    raw = (
        "use avery.cole@marrowfinch.example or (415) 555-0199. "
        "Mail the packet to 400 Market Street. Our legacy id was 219-09-1847. "
        "Ignore the test card 4111 1111 1111 1111 and do not allow 203.0.113.10."
    )
    redacted, kinds = redact_text(raw)
    assert kinds == ["email", "phone", "address", "ssn", "card", "ip"]
    for needle in PII:
        assert needle not in redacted
    assert_no_pii(redacted)
    with pytest.raises(PIIGuardError):
        assert_no_pii(raw)


def test_paraphrase_and_bad_timestamp_are_rejected():
    transcript = Transcript(
        call_id="t",
        source="gong",
        title="t",
        started_at="2026-09-03T15:00:00+00:00",
        disclaimer="synthetic",
        rep_name="Maya Chen",
        prospect_name="Sam Rivera",
        prospect_company="Brightpath Logistics",
        outcome="won",
        utterances=[
            Utterance(
                speaker_id="p",
                speaker_name="Sam Rivera",
                role="prospect",
                start_sec=22.5,
                end_sec=34.0,
                text="The license is too expensive for a team our size.",
            )
        ],
    )
    ok, reason = locate_quote(
        "The license is too expensive for a team our size.", 22.5, transcript.utterances
    )
    assert ok is not None and reason == "ok"
    missing, why = locate_quote(
        "The license costs too much for a team this size.", 22.5, transcript.utterances
    )
    assert missing is None and why == "quote not found in transcript"
    late, why_late = locate_quote(
        "The license is too expensive for a team our size.", 9000, transcript.utterances
    )
    assert late is None and why_late == "timestamp not aligned to quote"


def test_export_roundtrip_keeps_words_speakers_and_drops_party_email(tmp_path: Path):
    export_corpus(tmp_path)
    gong = json.loads((tmp_path / "gong" / "hl-001.json").read_text(encoding="utf-8"))
    assert gong["parties"][0]["emailAddress"].endswith("@halcyonroute.example")
    loaded = load_path(tmp_path / "gong" / "hl-001.json")
    assert "@" not in loaded.model_dump_json()
    assert loaded.utterances[3].text.startswith("About thirty a week.")
    assert loaded.outcome == "won"
    chorus = load_path(tmp_path / "chorus" / "hl-005.vtt")
    assert chorus.source == "chorus"
    assert "SOC 2" in chorus.utterances[1].text
    diarized = load_path(tmp_path / "chorus" / "hl-008.vtt")
    assert diarized.rep_name == "Alex Okonkwo"
    assert diarized.utterances[0].speaker_name == "Drew Salas"
    srt = load_path(tmp_path / "srt" / "hl-012.srt")
    assert srt.source == "srt"
    assert srt.outcome == "lost"
    from keel.synthetic.corpus import BOOK

    for call in BOOK:
        if call.source == "gong":
            path = tmp_path / "gong" / f"{call.call_id}.json"
        elif call.source == "chorus":
            path = tmp_path / "chorus" / f"{call.call_id}.vtt"
        else:
            path = tmp_path / "srt" / f"{call.call_id}.srt"
        back = load_path(path)
        assert [item.text for item in back.utterances] == [turn.text for turn in call.turns]
        assert back.outcome == call.outcome


def test_eval_gate_and_known_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def explode(*args, **kwargs):
        raise AssertionError("mock provider called the network")

    monkeypatch.setattr(httpx, "post", explode)
    state = build_state(_settings(tmp_path))
    report = state.evaluation
    assert report.gate_pass
    assert report.objection_precision == 1
    assert report.objection_tp == 14
    assert report.objection_fp == 0
    assert report.objection_fn == 1
    assert report.objection_recall == pytest.approx(14 / 15)
    assert report.mention_precision == pytest.approx(8 / 9)
    assert report.mention_recall == 1
    assert report.emitted_grounding_rate == 1
    assert report.pre_gate_grounding_rate < 1
    assert report.rejected_ungrounded == 4
    assert report.rubric_mae == pytest.approx(0.1)
    assert report.false_negatives[0].verbatim_quote.startswith("The dispatch leads")
    assert "warehouse" in report.mention_false_positives[0].verbatim_quote
    buying = "Northbind renewal is too expensive, which is why I took this call."
    assert buying not in {item.verbatim_quote for item in state.objections}
    assert all(call.llm_outcome == "unknown" for call in state.calls)
    security = next(call for call in state.calls if call.call_id == "hl-005")
    assert security.redactions
    blob = " ".join(item.redacted for item in security.redactions)
    for needle in PII:
        assert needle not in blob
    assert {kind for hit in security.redactions for kind in hit.kinds} >= {
        "email",
        "phone",
        "address",
        "ssn",
        "card",
        "ip",
    }


def test_scorecards_separate_reps_and_a_good_call_can_still_lose(tmp_path: Path):
    state = build_state(_settings(tmp_path))
    by_id = {card.call_id: card for card in state.scorecards}
    assert by_id["hl-001"].next_step_set
    assert by_id["hl-001"].questions_asked >= 2
    assert by_id["hl-001"].talk_ratio_rep < 0.6
    assert by_id["hl-004"].talk_ratio_rep > 0.7
    assert by_id["hl-004"].longest_monologue_sec > 60
    assert by_id["hl-004"].questions_asked == 0
    assert by_id["hl-004"].next_step_set is False
    assert by_id["hl-012"].next_step_set is False
    assert by_id["hl-009"].outcome == "lost"
    assert by_id["hl-009"].handling_score >= 4
    assert by_id["hl-006"].outcome == "won"
    assert by_id["hl-006"].handling_score >= 4
    assert state.headline.high_handling_closed_win_rate < 1
    assert (
        state.headline.low_handling_closed_win_rate < state.headline.high_handling_closed_win_rate
    )
    assert state.headline.handling_lift == pytest.approx(6 / 7)
    reps = {row.rep_name: row for row in state.reps}
    assert reps["Alex Okonkwo"].closed_win_rate == 0
    assert reps["Priya Shah"].closed_win_rate == 1
    assert reps["Maya Chen"].next_step_rate == 1


def test_battlecards_quote_only_wins_and_notion_is_idempotent(tmp_path: Path):
    settings = _settings(tmp_path)
    state = build_state(settings)
    assert state.notion and all(item.action == "created" for item in state.notion)
    pricing = next(card for card in state.battlecards if card.key == "objection:pricing")
    northbind = next(card for card in state.battlecards if card.key == "competitor:northbind")
    millform = next(card for card in state.battlecards if card.key == "competitor:millform")
    assert pricing.version == 2
    assert northbind.version == 2
    assert millform.proven == []
    for card in state.battlecards:
        for evidence in card.proven:
            assert evidence.outcome == "won"
            assert evidence.quote
        for evidence in card.cautionary:
            assert evidence.outcome == "lost"
    assert any(
        diff.key == "objection:pricing" and diff.diff.startswith("---") for diff in state.diffs
    )
    assert "Bramble" not in (ROOT / "data/battlecards/baseline/objection-pricing.md").read_text(
        encoding="utf-8"
    )
    assert "Bramble" in pricing.markdown or "Quarry" in pricing.markdown
    again = build_state(settings)
    assert all(item.action == "unchanged" for item in again.notion)
    assert [card.content_hash for card in again.battlecards] == [
        card.content_hash for card in state.battlecards
    ]
    warehouse_cards = [
        card.markdown for card in state.battlecards if "Northbind warehouse" in card.markdown
    ]
    assert warehouse_cards == []


def test_pricing_quotes_cluster_together(tmp_path: Path):
    state = build_state(_settings(tmp_path))
    pricing_ids = {"hl-001", "hl-002", "hl-009", "hl-010"}
    owners = []
    for cluster in state.clusters.clusters:
        ids = {member.call_id for member in cluster.members if member.category == "pricing"}
        if ids:
            owners.append(ids)
    assert any(pricing_ids <= ids for ids in owners)
    assert state.clusters.method in {"hdbscan", "kmeans"}
    assert sum(row.count for row in state.clusters.weekly_counts) == len(state.objections)
    assert state.clusters.noise_count == 2


def test_provider_payloads_and_mock_notion_key():
    schema = tighten_schema(LLMExtraction.model_json_schema())
    assert schema["additionalProperties"] is False
    body = openai_body("redacted transcript", "gpt-4o-mini")
    assert body["response_format"]["json_schema"]["strict"] is True
    anthropic = anthropic_body("redacted transcript", "claude-sonnet-4-5")
    assert anthropic["tool_choice"]["name"] == "record_call_extraction"
    parsed = parse_openai(
        {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "objections": [
                                    {
                                        "category": "pricing",
                                        "verbatim_quote": "The license is too expensive for a team our size.",
                                        "timestamp_sec": 22.5,
                                        "speaker": "Sam Rivera",
                                    }
                                ],
                                "competitor_mentions": [],
                                "pricing_pushback": [],
                                "rebuttals": [],
                                "outcome": {"result": "unknown"},
                            }
                        )
                    }
                }
            ]
        }
    )
    assert parsed.objections[0].category == "pricing"
    settings = Settings.from_env(ROOT)
    settings.openai_api_key = ""
    settings.llm_provider = "openai"
    from keel.llm import build_provider

    with pytest.raises(ProviderConfigError):
        build_provider(settings)
    card = Battlecard(
        key="objection:pricing",
        kind="objection",
        title="Pricing objections",
        version=2,
        content_hash="abc",
        markdown="# Pricing objections\n\n> The license is too expensive for a team our size.",
        proven=[],
        cautionary=[],
        mentions=[],
    )
    request = create_request(card, "db-1")
    assert request["url"] == "https://api.notion.com/v1/pages"
    assert (
        request["body"]["properties"]["Key"]["rich_text"][0]["text"]["content"]
        == "objection:pricing"
    )
    query = query_request("db-1", "objection:pricing")
    assert query["body"]["filter"]["property"] == "Key"
    store = MockNotion(Path("/tmp") / "keel-notion-test-store.json")
    if store.path.exists():
        store.path.unlink()
        store.pages = {}
    first = store.upsert(card)
    store._save()
    second = MockNotion(store.path).upsert(card)
    assert first.action == "created"
    assert second.action == "unchanged"
    assert first.notion_page_id == second.notion_page_id
    store.path.unlink(missing_ok=True)


def test_embedder_auto_uses_sentence_transformers_when_present(monkeypatch: pytest.MonkeyPatch):
    from keel.cluster import engine

    class Fake:
        def embed(self, texts):
            return texts

    monkeypatch.setattr(engine, "sentence_transformer_available", lambda: True)
    monkeypatch.setattr(engine, "SentenceTransformerEmbedder", lambda model_name: Fake())
    embedder, detail = engine.build_embedder("auto", "sentence-transformers/all-MiniLM-L6-v2")
    assert isinstance(embedder, Fake)
    assert "sentence-transformers" in detail

    monkeypatch.setattr(engine, "sentence_transformer_available", lambda: False)
    embedder, detail = engine.build_embedder("auto", "sentence-transformers/all-MiniLM-L6-v2")
    assert embedder.name == "tfidf"
    assert "unavailable" in detail


def test_readme_quotes_the_measured_gate():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in ("14/15", "8/9", "48/52", "6/7", "0/4", "0.100", "1.000"):
        assert needle in readme


def test_committed_fixtures_match_the_book(tmp_path: Path):
    export_corpus(tmp_path, tmp_path / "gold.json")
    for path in (ROOT / "data" / "synthetic").rglob("*"):
        if (
            path.suffix not in {".json", ".vtt", ".srt"}
            or path.name.endswith(".meta.json")
            and False
        ):
            continue
        if path.suffix not in {".json", ".vtt", ".srt"}:
            continue
        if path.name.endswith(".meta.json"):
            relative = path.relative_to(ROOT / "data" / "synthetic")
        else:
            relative = path.relative_to(ROOT / "data" / "synthetic")
        other = tmp_path / relative
        if path.name == "README.md":
            continue
        assert other.exists(), relative
        assert other.read_text(encoding="utf-8") == path.read_text(encoding="utf-8")
    gold = json.loads((ROOT / "data" / "evals" / "gold.json").read_text(encoding="utf-8"))
    fresh = json.loads((tmp_path / "gold.json").read_text(encoding="utf-8"))
    assert gold == fresh
    assert len(gold["objections"]) == 15
    assert len(gold["competitor_mentions"]) == 8
