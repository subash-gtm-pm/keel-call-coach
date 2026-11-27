"""Prompt rendered from a redacted transcript only."""

from __future__ import annotations

import hashlib

from keel.constants import DISCLAIMER, SELLER
from keel.models import Transcript
from keel.textutil import clock

SYSTEM_PROMPT = (
    "You extract sales-call evidence for a coaching tool. "
    "Return only JSON matching the schema. "
    "Every objection, competitor mention, pricing pushback, and rebuttal must copy a verbatim "
    "span from the transcript and the timestamp of the utterance that contains it. "
    "Do not paraphrase. Do not invent a quote, a speaker, or a timestamp. "
    "If you cannot point at the words, omit the item. "
    "The transcript has already been redacted. Do not try to restore emails, phone numbers, "
    "or other tokens in square brackets. "
    "Deal outcome is unknown to you. Set outcome.result to unknown unless the speakers "
    "explicitly say they are moving forward or passing. "
    f"The seller in this book is {SELLER}. Competitor names in this book are fictional."
)


def render_prompt(transcript: Transcript) -> str:
    lines = [
        f"Call {transcript.call_id}",
        transcript.title,
        DISCLAIMER,
        "Speaker lines follow. Copy quotes from these lines only.",
        "",
    ]
    for utterance in transcript.utterances:
        stamp = clock(utterance.start_sec)
        lines.append(
            f"[t={utterance.start_sec:.3f}s {stamp}] {utterance.speaker_name} ({utterance.role}): "
            f"{utterance.text}"
        )
    return "\n".join(lines)


def prompt_sha256(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()
