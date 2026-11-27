"""Deterministic offline extractor plus recorded hallucination fixtures.

The heuristic is the mock model. It only emits a quote by copying an utterance.
Recorded fixtures in data/fixtures/llm/hallucinations.json add ungrounded items so the
grounding gate has something to reject. No network calls.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from keel.lexicon import competitor_names
from keel.models import (
    LLMExtraction,
    LLMMention,
    LLMObjection,
    LLMOutcome,
    LLMPricingPushback,
    LLMRebuttal,
    Transcript,
)

BUYING_SIGNAL = re.compile(r"why I took this call", re.I)

# First match wins. Patterns are specific on purpose: a bare competitor name is a mention,
# not an objection, and incumbent pain stated as the reason for the meeting is not pushback.
RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "security",
        re.compile(
            r"security team will block|where the recordings are stored|before legal will sign",
            re.I,
        ),
    ),
    (
        "implementation",
        re.compile(
            r"how long does implementation take|cannot afford a six-month|six-month project",
            re.I,
        ),
    ),
    (
        "authority",
        re.compile(
            r"cannot approve this|procurement and my director|socialize this with our COO",
            re.I,
        ),
    ),
    ("timing", re.compile(r"not starting anything until next quarter|until next quarter", re.I)),
    ("pricing", re.compile(r"too expensive|over our budget|cheaper|sticker price|pay more", re.I)),
    ("integration", re.compile(r"will it integrate|another project", re.I)),
    (
        "competitor",
        re.compile(
            r"ripping it out feels risky|not sure this is different|"
            r"switching off Northbind|already covers dispatch",
            re.I,
        ),
    ),
)

NEXT_STEP = re.compile(
    r"\b(i will send|that is the next step|we can review it|on the kickoff)\b",
    re.I,
)


def categorize(text: str) -> str | None:
    if BUYING_SIGNAL.search(text):
        return None
    for category, pattern in RULES:
        if pattern.search(text):
            return category
    return None


def pricing_stance(text: str) -> str:
    lowered = text.lower()
    if "budget" in lowered:
        return "budget_cap"
    if "cheaper" in lowered or "sticker" in lowered or "pay more" in lowered:
        return "cheaper_alternative"
    if "discount" in lowered:
        return "discount_ask"
    return "too_expensive"


def technique_of(text: str) -> str:
    lowered = text.lower()
    if "come down" in lowered or "match the price" in lowered:
        return "discount"
    if "pilot" in lowered:
        return "pilot_offer"
    if "soc 2" in lowered or "encryption" in lowered:
        return "security_proof"
    if "payback" in lowered or "overtime you already pay" in lowered:
        return "roi_proof"
    if any(token in lowered for token in ("week two", "five weeks", "connector", "went live")):
        return "timeline_proof"
    if "customer" in lowered or "operator we onboarded" in lowered:
        return "customer_proof"
    if "module" in lowered or "feature list" in lowered:
        return "feature_dump"
    if "i hear you" in lowered or lowered.strip() == "i understand.":
        return "acknowledge_only"
    if "?" in text:
        return "question"
    return "generic"


def mention_sentiment(text: str) -> str:
    lowered = text.lower()
    if any(
        token in lowered for token in ("risky", "not sure", "switching", "cheaper", "too expensive")
    ):
        return "negative"
    if "payroll" in lowered or "screen" in lowered:
        return "comparison"
    return "neutral"


def load_hallucinations(path: Path) -> list[dict]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("items", []))


class MockLLM:
    """Offline model. `extract` reads redacted utterances, never the network."""

    name = "mock"

    def __init__(self, hallucination_path: Path | None = None) -> None:
        self.hallucination_path = hallucination_path

    def extract(self, prompt: str, transcript: Transcript) -> LLMExtraction:
        del prompt  # the pipeline already proved the prompt is redacted; extraction uses utterances
        objections: list[LLMObjection] = []
        mentions: list[LLMMention] = []
        rebuttals: list[LLMRebuttal] = []
        pushback: list[LLMPricingPushback] = []
        utterances = transcript.utterances
        for index, utterance in enumerate(utterances):
            for name in competitor_names(utterance.text):
                mentions.append(
                    LLMMention(
                        competitor=name,
                        verbatim_quote=utterance.text,
                        timestamp_sec=utterance.start_sec,
                        speaker=utterance.speaker_name,
                        sentiment=mention_sentiment(utterance.text),
                    )
                )
            if utterance.role != "prospect":
                continue
            category = categorize(utterance.text)
            if category is None:
                continue
            objections.append(
                LLMObjection(
                    category=category,
                    verbatim_quote=utterance.text,
                    timestamp_sec=utterance.start_sec,
                    speaker=utterance.speaker_name,
                    confidence=0.82,
                )
            )
            if category == "pricing":
                pushback.append(
                    LLMPricingPushback(
                        stance=pricing_stance(utterance.text),
                        verbatim_quote=utterance.text,
                        timestamp_sec=utterance.start_sec,
                        speaker=utterance.speaker_name,
                    )
                )
            reply = _next_rep(utterances, index)
            if reply is None:
                continue
            rebuttals.append(
                LLMRebuttal(
                    objection_quote=utterance.text,
                    verbatim_quote=reply.text,
                    timestamp_sec=reply.start_sec,
                    speaker=reply.speaker_name,
                    technique=technique_of(reply.text),
                )
            )
        outcome = _outcome(utterances)
        extraction = LLMExtraction(
            objections=objections,
            competitor_mentions=mentions,
            pricing_pushback=pushback,
            rebuttals=rebuttals,
            outcome=outcome,
        )
        return _append_hallucinations(extraction, transcript.call_id, self.hallucination_path)


def _next_rep(utterances, start_index: int):
    anchor = utterances[start_index]
    for utterance in utterances[start_index + 1 :]:
        if utterance.role != "rep":
            continue
        if utterance.start_sec - anchor.end_sec > 120:
            return None
        return utterance
    return None


def _outcome(utterances) -> LLMOutcome:
    for utterance in utterances:
        if utterance.role == "rep" and NEXT_STEP.search(utterance.text):
            return LLMOutcome(
                result="unknown",
                next_step=utterance.text,
                evidence_quote=utterance.text,
                timestamp_sec=utterance.start_sec,
            )
    return LLMOutcome(result="unknown")


def _append_hallucinations(
    extraction: LLMExtraction, call_id: str, path: Path | None
) -> LLMExtraction:
    if path is None:
        return extraction
    for item in load_hallucinations(path):
        if item.get("call_id") != call_id:
            continue
        kind = item.get("kind")
        if kind == "objection":
            extraction.objections.append(
                LLMObjection(
                    category=item["category"],
                    verbatim_quote=item["verbatim_quote"],
                    timestamp_sec=float(item["timestamp_sec"]),
                    speaker=item["speaker"],
                    confidence=float(item.get("confidence", 0.62)),
                )
            )
        elif kind == "rebuttal":
            extraction.rebuttals.append(
                LLMRebuttal(
                    objection_quote=item["objection_quote"],
                    verbatim_quote=item["verbatim_quote"],
                    timestamp_sec=float(item["timestamp_sec"]),
                    speaker=item["speaker"],
                    technique=item.get("technique", "generic"),
                )
            )
        elif kind == "mention":
            extraction.competitor_mentions.append(
                LLMMention(
                    competitor=item["competitor"],
                    verbatim_quote=item["verbatim_quote"],
                    timestamp_sec=float(item["timestamp_sec"]),
                    speaker=item["speaker"],
                    sentiment=item.get("sentiment", "neutral"),
                )
            )
    return extraction
