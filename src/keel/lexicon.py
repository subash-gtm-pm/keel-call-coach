"""Competitor names and the offline sales lexicon used by TF-IDF clustering."""

from __future__ import annotations

import re

COMPETITORS: tuple[str, ...] = ("Northbind", "Copperlane", "Millform")

_NAME = {name.lower(): name for name in COMPETITORS}


def competitor_names(text: str) -> list[str]:
    """Return canonical competitor names that appear as whole words."""
    found: list[str] = []
    for name in COMPETITORS:
        if re.search(rf"\b{re.escape(name)}\b", text, flags=re.I):
            found.append(name)
    return found


# Weighted tokens so the offline TF-IDF embedder can group short objection lines
# that share a sales idea but not a long shared phrase. The sentence-transformers
# path embeds the raw quote and does not use this list.
LEXICON: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("lex_pricing", re.compile(r"\b(expensive|cheaper|budget|sticker|price|pay more)\b", re.I)),
    ("lex_northbind", re.compile(r"\bnorthbind\b", re.I)),
    ("lex_copperlane", re.compile(r"\bcopperlane\b", re.I)),
    ("lex_millform", re.compile(r"\bmillform\b", re.I)),
    (
        "lex_security",
        re.compile(r"\b(soc 2|security team|recordings are stored|legal will sign)\b", re.I),
    ),
    (
        "lex_implementation",
        re.compile(r"\b(implementation|six-month|new screen)\b", re.I),
    ),
    (
        "lex_authority",
        re.compile(r"\b(cannot approve|procurement|socialize|coo)\b", re.I),
    ),
    ("lex_timing", re.compile(r"\bnext quarter\b", re.I)),
    ("lex_integration", re.compile(r"\b(integrate|salesforce)\b", re.I)),
)


def lexicon_document(text: str) -> str:
    tags = [tag for tag, pattern in LEXICON if pattern.search(text)]
    if not tags:
        return text
    boost = " ".join(tags)
    return f"{text} {boost} {boost} {boost}"
