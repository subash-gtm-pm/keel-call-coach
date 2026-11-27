"""End-to-end demo: ingest, redact, extract, ground, cluster, coach, publish."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from keel.battlecard.generator import build_battlecards, suppress_reason
from keel.cluster.engine import build_embedder, cluster_objections
from keel.coaching.scorecard import rollup_reps, rubric_score, score_call
from keel.config import Settings
from keel.constants import DISCLAIMER, SELLER
from keel.evals.runner import evaluate
from keel.extract.grounding import ground_extraction, locate_quote
from keel.ingest.captions import discover, load_path
from keel.llm import build_provider
from keel.llm.prompts import prompt_sha256, render_prompt
from keel.models import (
    CallView,
    DemoState,
    Headline,
    PairStat,
    PricingPushback,
    PublishedMention,
    PublishedObjection,
    PublishedRebuttal,
    RejectedItem,
    Transcript,
)
from keel.notion.sync import MockNotion
from keel.privacy.redact import assert_no_pii, redact_transcript
from keel.slack.digest import build_payload, deliver, week_ending
from keel.synthetic.export import export_corpus
from keel.textutil import pct


def _quoted_rows(extraction) -> list[tuple[str, float | None]]:
    rows: list[tuple[str, float | None]] = []
    for item in extraction.objections:
        rows.append((item.verbatim_quote, item.timestamp_sec))
    for item in extraction.competitor_mentions:
        rows.append((item.verbatim_quote, item.timestamp_sec))
    for item in extraction.pricing_pushback:
        rows.append((item.verbatim_quote, item.timestamp_sec))
    for item in extraction.rebuttals:
        rows.append((item.verbatim_quote, item.timestamp_sec))
    if extraction.outcome.evidence_quote:
        rows.append((extraction.outcome.evidence_quote, extraction.outcome.timestamp_sec))
    return rows


def _pair_stats(rebuttals: list[PublishedRebuttal], calls: dict[str, Transcript]) -> list[PairStat]:
    grouped: dict[tuple[str, str], set[str]] = {}
    for item in rebuttals:
        grouped.setdefault((item.category, item.technique), set()).add(item.call_id)
    rows: list[PairStat] = []
    for (category, technique), call_ids in grouped.items():
        wins = sum(1 for call_id in call_ids if calls[call_id].outcome == "won")
        losses = sum(1 for call_id in call_ids if calls[call_id].outcome == "lost")
        closed = wins + losses
        rows.append(
            PairStat(
                category=category,
                technique=technique,
                wins=wins,
                losses=losses,
                n_closed=closed,
                closed_win_rate=(wins / closed) if closed else None,
            )
        )
    rows.sort(key=lambda row: (-row.n_closed, row.category, row.technique))
    return rows


def _headline(
    transcripts: list[Transcript],
    scorecards,
    objections: list[PublishedObjection],
) -> Headline:
    by_id = {item.call_id: item for item in transcripts}
    closed = [card for card in scorecards if card.outcome in {"won", "lost"}]
    wins = sum(1 for card in closed if card.outcome == "won")
    losses = sum(1 for card in closed if card.outcome == "lost")

    def band(low: float | None, high: float | None, floor: float, ceil: float):
        chosen = []
        for card in closed:
            if card.handling_score is None:
                continue
            if floor <= card.handling_score <= ceil:
                chosen.append(card)
        band_wins = sum(1 for card in chosen if card.outcome == "won")
        band_losses = sum(1 for card in chosen if card.outcome == "lost")
        rate = (band_wins / len(chosen)) if chosen else None
        return rate, band_wins, band_losses

    high_rate, high_wins, high_losses = band(None, None, 4, 5)
    low_rate, low_wins, low_losses = band(None, None, 1, 2)
    lift = None
    if high_rate is not None and low_rate is not None:
        lift = high_rate - low_rate
    pricing_ids = {item.call_id for item in objections if item.category == "pricing"}
    pricing_closed = [
        by_id[call_id] for call_id in pricing_ids if by_id[call_id].outcome in {"won", "lost"}
    ]
    pricing_wins = sum(1 for call in pricing_closed if call.outcome == "won")
    pricing_losses = sum(1 for call in pricing_closed if call.outcome == "lost")
    return Headline(
        calls=len(transcripts),
        closed_wins=wins,
        closed_losses=losses,
        closed_win_rate=(wins / len(closed)) if closed else None,
        high_handling_closed_win_rate=high_rate,
        high_handling_wins=high_wins,
        high_handling_losses=high_losses,
        low_handling_closed_win_rate=low_rate,
        low_handling_wins=low_wins,
        low_handling_losses=low_losses,
        handling_lift=lift,
        objections_published=len(objections),
        pricing_closed_win_rate=(pricing_wins / len(pricing_closed)) if pricing_closed else None,
        pricing_wins=pricing_wins,
        pricing_losses=pricing_losses,
    )


def _published_grounding(objections, mentions, rebuttals, pushback, calls) -> float:
    rows: list[tuple[str, float, str]] = []
    for item in objections:
        rows.append((item.verbatim_quote, item.timestamp_sec, item.call_id))
    for item in mentions:
        rows.append((item.verbatim_quote, item.timestamp_sec, item.call_id))
    for item in rebuttals:
        rows.append((item.verbatim_quote, item.timestamp_sec, item.call_id))
    for item in pushback:
        rows.append((item.verbatim_quote, item.timestamp_sec, item.call_id))
    if not rows:
        return 1.0
    ok = 0
    for quote, stamp, call_id in rows:
        utterance, _reason = locate_quote(quote, stamp, calls[call_id].utterances)
        if utterance is not None:
            ok += 1
    return ok / len(rows)


def build_state(settings: Settings | None = None) -> DemoState:
    settings = settings or Settings.from_env()
    export_corpus(settings.synthetic_dir, settings.root / "data" / "evals" / "gold.json")
    paths = discover(settings.synthetic_dir)
    transcripts = [load_path(path) for path in paths]
    provider = build_provider(settings)
    embedder, embedder_detail = build_embedder(settings.embedder, settings.st_model)

    views: list[CallView] = []
    objections: list[PublishedObjection] = []
    mentions: list[PublishedMention] = []
    rebuttals: list[PublishedRebuttal] = []
    pushback: list[PricingPushback] = []
    rejected: list[RejectedItem] = []
    raw_items = 0
    grounded_raw = 0
    by_call = {item.call_id: item for item in transcripts}

    for transcript in transcripts:
        redacted, redactions = redact_transcript(transcript)
        prompt = render_prompt(redacted)
        assert_no_pii(prompt)
        raw = provider.extract(prompt, redacted)
        for quote, stamp in _quoted_rows(raw):
            raw_items += 1
            utterance, _reason = locate_quote(quote, stamp, redacted.utterances)
            if utterance is not None:
                grounded_raw += 1
        grounded, dropped = ground_extraction(raw, redacted)
        rejected.extend(dropped)
        for item in grounded.objections:
            objections.append(
                PublishedObjection(
                    call_id=transcript.call_id,
                    category=item.category,
                    verbatim_quote=item.verbatim_quote,
                    timestamp_sec=item.timestamp_sec,
                    speaker=item.speaker,
                    confidence=item.confidence,
                )
            )
        for item in grounded.competitor_mentions:
            mention = PublishedMention(
                call_id=transcript.call_id,
                competitor=item.competitor,
                verbatim_quote=item.verbatim_quote,
                timestamp_sec=item.timestamp_sec,
                speaker=item.speaker,
                sentiment=item.sentiment,
            )
            mentions.append(
                mention.model_copy(
                    update={"suppressed_reason": suppress_reason(item.verbatim_quote)}
                )
            )
        for item in grounded.pricing_pushback:
            pushback.append(
                PricingPushback(
                    call_id=transcript.call_id,
                    stance=item.stance,
                    verbatim_quote=item.verbatim_quote,
                    timestamp_sec=item.timestamp_sec,
                    speaker=item.speaker,
                )
            )
        category_by_quote = {item.verbatim_quote: item.category for item in grounded.objections}
        for item in grounded.rebuttals:
            objection = next(
                (row for row in grounded.objections if row.verbatim_quote == item.objection_quote),
                None,
            )
            latency = 0.0 if objection is None else item.timestamp_sec - objection.timestamp_sec
            rebuttals.append(
                PublishedRebuttal(
                    call_id=transcript.call_id,
                    objection_quote=item.objection_quote,
                    category=category_by_quote.get(item.objection_quote, "other"),
                    verbatim_quote=item.verbatim_quote,
                    timestamp_sec=item.timestamp_sec,
                    speaker=item.speaker,
                    technique=item.technique,
                    rubric_score=rubric_score(item.technique, item.verbatim_quote, latency),
                    outcome=transcript.outcome,
                    latency_sec=latency,
                )
            )
        views.append(
            CallView(
                call_id=transcript.call_id,
                source=transcript.source,
                title=transcript.title,
                started_at=transcript.started_at,
                rep_name=transcript.rep_name,
                prospect_name=transcript.prospect_name,
                prospect_company=transcript.prospect_company,
                outcome=transcript.outcome,
                amount=transcript.amount,
                synthetic=transcript.synthetic,
                utterances=redacted.utterances,
                redactions=redactions,
                prompt_sha256=prompt_sha256(prompt),
                pii_clear=True,
                llm_outcome=grounded.outcome.result,
            )
        )

    # Scorecards read the redacted transcript so coaching never depends on raw PII text
    # except where the words were not PII. Utterance text on `transcripts` is still original;
    # pass the redacted copy stored on the view by rebuilding a thin transcript.
    redacted_calls = []
    for transcript, view in zip(transcripts, views, strict=True):
        redacted_calls.append(transcript.model_copy(update={"utterances": view.utterances}))
    redacted_by_id = {item.call_id: item for item in redacted_calls}

    scorecards = [
        score_call(
            redacted_by_id[call.call_id],
            [item for item in objections if item.call_id == call.call_id],
            [item for item in rebuttals if item.call_id == call.call_id],
        )
        for call in redacted_calls
    ]
    reps = rollup_reps(scorecards)
    pairs = _pair_stats(rebuttals, by_call)
    clusters = cluster_objections(
        objections,
        transcripts,
        embedder,
        embedder_detail,
        settings.cluster_method,
    )
    cards, diffs = build_battlecards(
        objections, mentions, rebuttals, transcripts, settings.root, settings.output_dir
    )
    notion = MockNotion(
        settings.output_dir / "notion" / "store.json",
        database_id=settings.notion_database_id or "mock-battlecards",
    ).upsert_many(cards)
    if settings.notion_mode == "live":
        from keel.notion.sync import LiveNotion

        notion = LiveNotion(
            settings.notion_token, settings.notion_database_id, settings.notion_version
        ).upsert_many(cards)

    mae, rubric_n = _rubric(settings)
    ungrounded = sum(
        1 for item in rejected if item.reason != "objection quote is not a published objection"
    )
    emitted = _published_grounding(objections, mentions, rebuttals, pushback, redacted_by_id)
    report = evaluate(
        objections,
        mentions,
        raw_items=raw_items,
        grounded_raw_items=grounded_raw,
        rejected_ungrounded=ungrounded,
        emitted_grounding_rate=emitted,
        rubric_mae=mae,
        rubric_n=rubric_n,
        settings=settings,
    )
    headline = _headline(transcripts, scorecards, objections)
    week = week_ending([item.started_at for item in transcripts])
    payload = build_payload(
        week=week,
        reps=reps,
        pairs=pairs,
        rejected=ungrounded,
        objection_recall=report.objection_recall,
        objection_precision=report.objection_precision,
        handling_lift=headline.handling_lift,
    )
    slack = deliver(payload, settings.slack_mode, settings.slack_webhook_url, week)
    state = DemoState(
        generated_at=datetime.now(UTC).replace(microsecond=0).isoformat(),
        synthetic=True,
        disclaimer=DISCLAIMER,
        seller=SELLER,
        llm_provider=settings.llm_provider,
        embedder=embedder.name,
        embedder_detail=embedder_detail,
        notion_mode="live" if settings.notion_mode == "live" else "mock",
        slack_mode=slack.mode,
        calls=views,
        objections=objections,
        mentions=mentions,
        rebuttals=rebuttals,
        pricing_pushback=pushback,
        rejected=rejected,
        clusters=clusters,
        battlecards=cards,
        diffs=diffs,
        scorecards=scorecards,
        reps=reps,
        pairs=pairs,
        notion=notion,
        slack=slack,
        evaluation=report,
        headline=headline,
    )
    _write(state, settings)
    return state


def _rubric(settings: Settings) -> tuple[float, int]:
    from keel.coaching.scorecard import rubric_mae

    return rubric_mae(settings.root / "data" / "evals" / "rubric_calibration.json")


def _write(state: DemoState, settings: Settings) -> None:
    out = settings.output_dir / "demo"
    out.mkdir(parents=True, exist_ok=True)
    (out / "state.json").write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (out / "eval.json").write_text(
        state.evaluation.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (out / "slack.json").write_text(
        json.dumps(state.slack.model_dump(), indent=2) + "\n", encoding="utf-8"
    )
    (out / "notion.json").write_text(
        json.dumps([item.model_dump() for item in state.notion], indent=2) + "\n", encoding="utf-8"
    )
    card_dir = out / "battlecards"
    card_dir.mkdir(exist_ok=True)
    for card in state.battlecards:
        (card_dir / f"{card.key.replace(':', '-')}.md").write_text(card.markdown, encoding="utf-8")
    diff_dir = out / "diffs"
    diff_dir.mkdir(exist_ok=True)
    for diff in state.diffs:
        (diff_dir / f"{diff.key.replace(':', '-')}.diff").write_text(diff.diff, encoding="utf-8")
    (out / "summary.txt").write_text(render_summary(state), encoding="utf-8")


def render_summary(state: DemoState) -> str:
    headline = state.headline
    evaluation = state.evaluation
    created = sum(1 for item in state.notion if item.action == "created")
    updated = sum(1 for item in state.notion if item.action == "updated")
    unchanged = sum(1 for item in state.notion if item.action == "unchanged")
    lines = [
        "Keel demo · synthetic Halcyon Route book",
        state.disclaimer,
        "",
        f"provider={state.llm_provider}  embedder={state.embedder}  notion={state.notion_mode}  slack={state.slack_mode}",
        f"embedder detail: {state.embedder_detail}",
        f"cluster method: {state.clusters.method} ({state.clusters.detail})",
        "",
        f"calls                         {headline.calls}",
        f"closed win rate               {pct(headline.closed_win_rate)} ({headline.closed_wins}/{headline.closed_wins + headline.closed_losses})",
        f"objections published          {headline.objections_published}",
        f"ungrounded rejected           {evaluation.rejected_ungrounded}",
        f"objection precision           {evaluation.objection_precision:.3f}  (tp {evaluation.objection_tp} fp {evaluation.objection_fp})",
        f"objection recall              {evaluation.objection_recall:.3f}  (fn {evaluation.objection_fn})",
        f"objection f1                  {evaluation.objection_f1:.3f}",
        f"mention precision             {evaluation.mention_precision:.3f}  (fp {evaluation.mention_fp})",
        f"mention recall                {evaluation.mention_recall:.3f}",
        f"pre-gate grounding            {evaluation.pre_gate_grounding_rate:.3f}  ({evaluation.grounded_raw_items}/{evaluation.raw_items})",
        f"emitted grounding             {evaluation.emitted_grounding_rate:.3f}",
        f"rubric MAE                    {evaluation.rubric_mae:.3f}  (n {evaluation.rubric_n})",
        f"handling >=4 closed win rate  {pct(headline.high_handling_closed_win_rate)} ({headline.high_handling_wins}/{headline.high_handling_wins + headline.high_handling_losses})",
        f"handling <=2 closed win rate  {pct(headline.low_handling_closed_win_rate)} ({headline.low_handling_wins}/{headline.low_handling_wins + headline.low_handling_losses})",
        f"handling lift                 {pct(headline.handling_lift)}",
        f"pricing closed win rate       {pct(headline.pricing_closed_win_rate)} ({headline.pricing_wins}/{headline.pricing_wins + headline.pricing_losses})",
        f"notion upserts                {created} created, {updated} updated, {unchanged} unchanged",
        f"battlecards                   {len(state.battlecards)}  diffs {len(state.diffs)}",
        f"eval gate                     {'pass' if evaluation.gate_pass else 'FAIL'}",
    ]
    if evaluation.gate_failures:
        lines.extend(f"  - {item}" for item in evaluation.gate_failures)
    return "\n".join(lines) + "\n"


def stable_id(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
