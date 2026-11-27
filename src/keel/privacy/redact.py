"""PII redaction. Runs before any prompt is built."""

from __future__ import annotations

import re

from keel.models import RedactionView, Transcript, Utterance

Pattern = tuple[str, re.Pattern[str], str]

PATTERNS: tuple[Pattern, ...] = (
    ("email", re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[EMAIL]"),
    (
        "phone",
        re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?)[-.\s]\d{3}[-.\s]\d{4}\b"),
        "[PHONE]",
    ),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    ("card", re.compile(r"\b(?:\d{4}[ -]){3}\d{4}\b"), "[CARD]"),
    ("ip", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
    (
        "address",
        re.compile(
            r"\b\d{1,5}\s+(?:[A-Za-z]+\s+){1,4}"
            r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way)\b",
            re.I,
        ),
        "[ADDRESS]",
    ),
)


class PIIGuardError(RuntimeError):
    """Raised when a prompt still contains a PII pattern."""


def redact_text(text: str) -> tuple[str, list[str]]:
    occupied: list[tuple[int, int]] = []
    hits: list[tuple[int, int, str, str]] = []
    for kind, pattern, token in PATTERNS:
        for match in pattern.finditer(text):
            span = match.span()
            if any(span[0] < end and span[1] > start for start, end in occupied):
                continue
            occupied.append(span)
            hits.append((span[0], span[1], kind, token))
    if not hits:
        return text, []
    hits.sort()
    parts: list[str] = []
    kinds: list[str] = []
    cursor = 0
    for start, end, kind, token in hits:
        parts.append(text[cursor:start])
        parts.append(token)
        kinds.append(kind)
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts), kinds


def redact_transcript(transcript: Transcript) -> tuple[Transcript, list[RedactionView]]:
    views: list[RedactionView] = []
    utterances: list[Utterance] = []
    for index, utterance in enumerate(transcript.utterances):
        redacted, kinds = redact_text(utterance.text)
        if kinds:
            views.append(
                RedactionView(
                    utterance_index=index,
                    original=utterance.text,
                    redacted=redacted,
                    kinds=kinds,
                )
            )
        utterances.append(utterance.model_copy(update={"text": redacted}))
    return transcript.model_copy(update={"utterances": utterances}), views


def pii_kinds(text: str) -> list[str]:
    found: list[str] = []
    for kind, pattern, _token in PATTERNS:
        if pattern.search(text):
            found.append(kind)
    return found


def assert_no_pii(text: str) -> None:
    found = pii_kinds(text)
    if found:
        kinds = ", ".join(found)
        raise PIIGuardError(f"Refusing LLM call: prompt still matches PII patterns ({kinds}).")
