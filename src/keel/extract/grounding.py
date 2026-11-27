"""Reject extracted items whose quote is not a verbatim span at the cited timestamp."""

from __future__ import annotations

import re

from keel.models import (
    LLMExtraction,
    LLMMention,
    LLMObjection,
    LLMPricingPushback,
    LLMRebuttal,
    RejectedItem,
    Transcript,
    Utterance,
)

_MIN_QUOTE = 12


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def locate_quote(
    quote: str,
    timestamp_sec: float | None,
    utterances: list[Utterance],
    window_sec: float = 5.0,
) -> tuple[Utterance | None, str]:
    if quote is None or not str(quote).strip():
        return None, "empty quote"
    if timestamp_sec is None:
        return None, "missing timestamp"
    normalized_quote = normalize(quote)
    if len(normalized_quote) < _MIN_QUOTE:
        return None, "quote too short to be evidence"
    found_time_mismatch = False
    for utterance in utterances:
        normalized_utterance = normalize(utterance.text)
        if normalized_quote not in normalized_utterance:
            continue
        if utterance.start_sec - window_sec <= timestamp_sec <= utterance.end_sec + window_sec:
            return utterance, "ok"
        found_time_mismatch = True
    if found_time_mismatch:
        return None, "timestamp not aligned to quote"
    return None, "quote not found in transcript"


def _reject(call_id: str, kind: str, reason: str, quote: str, timestamp, speaker) -> RejectedItem:
    return RejectedItem(
        call_id=call_id,
        kind=kind,
        reason=reason,
        verbatim_quote=quote or "",
        timestamp_sec=timestamp,
        speaker=speaker,
    )


def ground_extraction(
    extraction: LLMExtraction, transcript: Transcript
) -> tuple[LLMExtraction, list[RejectedItem]]:
    """Return a copy that contains only grounded items, plus everything that was dropped."""
    kept_objections: list[LLMObjection] = []
    kept_mentions: list[LLMMention] = []
    kept_pushback: list[LLMPricingPushback] = []
    kept_rebuttals: list[LLMRebuttal] = []
    rejected: list[RejectedItem] = []
    call_id = transcript.call_id

    for item in extraction.objections:
        utterance, reason = locate_quote(
            item.verbatim_quote, item.timestamp_sec, transcript.utterances
        )
        if utterance is None:
            rejected.append(
                _reject(
                    call_id,
                    "objection",
                    reason,
                    item.verbatim_quote,
                    item.timestamp_sec,
                    item.speaker,
                )
            )
            continue
        kept_objections.append(item.model_copy(update={"speaker": utterance.speaker_name}))

    for item in extraction.competitor_mentions:
        utterance, reason = locate_quote(
            item.verbatim_quote, item.timestamp_sec, transcript.utterances
        )
        if utterance is None:
            rejected.append(
                _reject(
                    call_id,
                    "mention",
                    reason,
                    item.verbatim_quote,
                    item.timestamp_sec,
                    item.speaker,
                )
            )
            continue
        kept_mentions.append(item.model_copy(update={"speaker": utterance.speaker_name}))

    for item in extraction.pricing_pushback:
        utterance, reason = locate_quote(
            item.verbatim_quote, item.timestamp_sec, transcript.utterances
        )
        if utterance is None:
            rejected.append(
                _reject(
                    call_id,
                    "pricing_pushback",
                    reason,
                    item.verbatim_quote,
                    item.timestamp_sec,
                    item.speaker,
                )
            )
            continue
        kept_pushback.append(item.model_copy(update={"speaker": utterance.speaker_name}))

    published_objection_quotes = {normalize(item.verbatim_quote) for item in kept_objections}
    for item in extraction.rebuttals:
        utterance, reason = locate_quote(
            item.verbatim_quote, item.timestamp_sec, transcript.utterances
        )
        if utterance is None:
            rejected.append(
                _reject(
                    call_id,
                    "rebuttal",
                    reason,
                    item.verbatim_quote,
                    item.timestamp_sec,
                    item.speaker,
                )
            )
            continue
        if normalize(item.objection_quote) not in published_objection_quotes:
            rejected.append(
                _reject(
                    call_id,
                    "rebuttal",
                    "objection quote is not a published objection",
                    item.verbatim_quote,
                    item.timestamp_sec,
                    item.speaker,
                )
            )
            continue
        kept_rebuttals.append(item.model_copy(update={"speaker": utterance.speaker_name}))

    outcome = extraction.outcome
    if outcome.evidence_quote:
        utterance, reason = locate_quote(
            outcome.evidence_quote, outcome.timestamp_sec, transcript.utterances
        )
        if utterance is None:
            rejected.append(
                _reject(
                    call_id,
                    "outcome",
                    reason,
                    outcome.evidence_quote,
                    outcome.timestamp_sec,
                    None,
                )
            )
            outcome = outcome.model_copy(
                update={"evidence_quote": None, "next_step": None, "timestamp_sec": None}
            )

    grounded = LLMExtraction(
        objections=kept_objections,
        competitor_mentions=kept_mentions,
        pricing_pushback=kept_pushback,
        rebuttals=kept_rebuttals,
        outcome=outcome,
    )
    return grounded, rejected
