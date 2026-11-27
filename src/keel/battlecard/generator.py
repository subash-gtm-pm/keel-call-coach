"""Versioned battlecards. Proven lines come only from won calls."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
from pathlib import Path

from keel.constants import DISCLAIMER, SELLER
from keel.models import (
    Battlecard,
    CardDiff,
    Evidence,
    PublishedMention,
    PublishedObjection,
    PublishedRebuttal,
    Transcript,
)
from keel.textutil import clock

_FACILITY = re.compile(r"\bNorthbind\s+warehouse\b", re.I)

_TALK: dict[str, list[str]] = {
    "pricing": [
        "Repeat the number they used, then stop.",
        "Put one won-call payback proof on the table before anyone says discount.",
        "Ask which line the economic buyer already watches.",
        "Set the next step before you leave the call.",
    ],
    "competitor": [
        "Name the slice of work that actually moves, and leave the rest of the incumbent in place.",
        "Use a won-call migration story with a time box, not a module tour.",
        "Ask which screen their operators already trust.",
        "Send the one-page note and book the ops lead.",
    ],
    "security": [
        "Answer the control they asked about. Do not change the subject to a product tour.",
        "Offer the SOC 2 packet and name the reviewer who should receive it.",
        "Ask for a twenty-minute security call.",
        "Send the packet the same day.",
    ],
    "integration": [
        "Name the connector and the week it usually turns on.",
        "Ask which objects have to exist on day one.",
        "Send the field map.",
        "Book the review before you hang up.",
    ],
    "implementation": [
        "Answer the calendar question with a won-call go-live, not a platform story.",
        "Offer a one-site pilot instead of a full cutover.",
        "Ask which site is loud enough to learn from.",
        "Send the pilot scope.",
    ],
    "authority": [
        "Ask who signs, and stop presenting.",
        "Offer a short note their director can read without you in the room.",
        "Book the date the signer is back.",
        "Do not fill the silence with a module list.",
    ],
    "timing": [
        "Separate the pilot start from the contract date.",
        "Name who has to be on the kickoff for the pilot to be real.",
        "Put the later contract date in writing.",
        "Send the agenda the same day.",
    ],
}


def suppress_reason(quote: str) -> str | None:
    if _FACILITY.search(quote):
        return "facility_name_collision"
    return None


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _evidence_from_objection(item: PublishedObjection, calls: dict[str, Transcript]) -> Evidence:
    call = calls[item.call_id]
    return Evidence(
        call_id=item.call_id,
        speaker=item.speaker,
        prospect_company=call.prospect_company,
        timestamp_sec=item.timestamp_sec,
        quote=item.verbatim_quote,
        outcome=call.outcome,
    )


def _evidence_from_rebuttal(item: PublishedRebuttal, calls: dict[str, Transcript]) -> Evidence:
    call = calls[item.call_id]
    return Evidence(
        call_id=item.call_id,
        speaker=item.speaker,
        prospect_company=call.prospect_company,
        timestamp_sec=item.timestamp_sec,
        quote=item.verbatim_quote,
        outcome=item.outcome,
        technique=item.technique,
        rubric_score=item.rubric_score,
    )


def _quote_line(evidence: Evidence) -> str:
    score = f", rubric {evidence.rubric_score}/5" if evidence.rubric_score is not None else ""
    technique = f", {evidence.technique}" if evidence.technique else ""
    return (
        f"> {evidence.quote}\n"
        f"> — {evidence.speaker}, {evidence.prospect_company}, "
        f"t={clock(evidence.timestamp_sec)}, {evidence.call_id}, {evidence.outcome}"
        f"{technique}{score}"
    )


def _shell(kind: str, key_name: str) -> list[str]:
    if kind == "competitor":
        return [
            f"Treat {key_name} as the incumbent until the buyer says otherwise.",
            "Move one workflow. Do not pitch a rip-and-replace.",
            "Ask which screen the operators trust today.",
            "If the only lever you have left is a discount, the card has failed.",
        ]
    return _TALK.get(
        key_name,
        [
            "Acknowledge the objection in their words.",
            "Use a proof from a won call, or say you do not have one yet.",
            "Ask a question that makes them apply the proof.",
            "Set a next step.",
        ],
    )


def _render_body(
    *,
    title: str,
    key: str,
    buyer_lines: list[Evidence],
    proven: list[Evidence],
    cautionary: list[Evidence],
    steps: list[str],
) -> str:
    parts = [
        f"# {title}",
        "",
        f"Key: `{key}`",
        "",
        DISCLAIMER,
        "",
        f"Seller: {SELLER}. Quotes below are copied from the synthetic book. "
        "Proven means the CRM outcome on that call was won.",
        "",
        "## What buyers say",
        "",
    ]
    if buyer_lines:
        parts.extend(_quote_line(item) + "\n" for item in buyer_lines)
    else:
        parts.append("No grounded buyer line for this card yet.")
        parts.append("")
    parts.extend(["## Proven rebuttal", ""])
    if proven:
        parts.append("Won calls only, highest rubric score first.")
        parts.append("")
        parts.extend(_quote_line(item) + "\n" for item in proven)
    else:
        parts.append("No won-call rebuttal is on file yet. Do not invent one.")
        parts.append("")
    parts.extend(["## What showed up on losses", ""])
    if cautionary:
        parts.extend(_quote_line(item) + "\n" for item in cautionary)
    else:
        parts.append("No lost-call rebuttal is on file for this card.")
        parts.append("")
    parts.extend(["## Talk track", ""])
    for index, step in enumerate(steps, start=1):
        parts.append(f"{index}. {step}")
    parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _rank(items: list[PublishedRebuttal]) -> list[PublishedRebuttal]:
    return sorted(items, key=lambda item: (-item.rubric_score, item.call_id))


class _Draft:
    def __init__(self, key: str, kind: str, title: str, body: str, proven, cautionary, mentions):
        self.key = key
        self.kind = kind
        self.title = title
        self.body = body
        self.proven = proven
        self.cautionary = cautionary
        self.mentions = mentions


def _objection_drafts(
    objections: list[PublishedObjection],
    rebuttals: list[PublishedRebuttal],
    calls: dict[str, Transcript],
) -> list[_Draft]:
    categories = sorted({item.category for item in objections})
    drafts: list[_Draft] = []
    for category in categories:
        group = [item for item in objections if item.category == category]
        related = [item for item in rebuttals if item.category == category]
        proven = [
            _evidence_from_rebuttal(item, calls) for item in _rank(related) if item.outcome == "won"
        ][:3]
        cautionary = [
            _evidence_from_rebuttal(item, calls)
            for item in _rank(related)
            if item.outcome == "lost"
        ][:3]
        buyer = [_evidence_from_objection(item, calls) for item in group]
        title = f"{category.replace('_', ' ').title()} objections"
        key = f"objection:{category}"
        body = _render_body(
            title=title,
            key=key,
            buyer_lines=buyer,
            proven=proven,
            cautionary=cautionary,
            steps=_shell("objection", category),
        )
        drafts.append(_Draft(key, "objection", title, body, proven, cautionary, []))
    return drafts


def _competitor_drafts(
    mentions: list[PublishedMention],
    rebuttals: list[PublishedRebuttal],
    calls: dict[str, Transcript],
) -> list[_Draft]:
    names = sorted({item.competitor for item in mentions if not item.suppressed_reason})
    drafts: list[_Draft] = []
    for name in names:
        visible = [
            item for item in mentions if item.competitor == name and not item.suppressed_reason
        ]
        related = [
            item
            for item in rebuttals
            if name.lower() in item.objection_quote.lower()
            or name.lower() in item.verbatim_quote.lower()
        ]
        proven = [
            _evidence_from_rebuttal(item, calls) for item in _rank(related) if item.outcome == "won"
        ][:3]
        cautionary = [
            _evidence_from_rebuttal(item, calls)
            for item in _rank(related)
            if item.outcome == "lost"
        ][:3]
        buyer = [
            Evidence(
                call_id=item.call_id,
                speaker=item.speaker,
                prospect_company=calls[item.call_id].prospect_company,
                timestamp_sec=item.timestamp_sec,
                quote=item.verbatim_quote,
                outcome=calls[item.call_id].outcome,
            )
            for item in visible
        ]
        title = f"{name} battlecard"
        key = f"competitor:{name.lower()}"
        body = _render_body(
            title=title,
            key=key,
            buyer_lines=buyer,
            proven=proven,
            cautionary=cautionary,
            steps=_shell("competitor", name),
        )
        drafts.append(_Draft(key, "competitor", title, body, proven, cautionary, buyer))
    return drafts


def _load_baseline(directory: Path) -> dict[str, dict]:
    manifest_path = directory / "manifest.json"
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    loaded: dict[str, dict] = {}
    for key, row in manifest.items():
        text = (directory / row["path"]).read_text(encoding="utf-8")
        loaded[key] = {"version": int(row["version"]), "text": text, "hash": _hash(text)}
    return loaded


def _load_history(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def build_battlecards(
    objections: list[PublishedObjection],
    mentions: list[PublishedMention],
    rebuttals: list[PublishedRebuttal],
    transcripts: list[Transcript],
    root: Path,
    out_dir: Path,
) -> tuple[list[Battlecard], list[CardDiff]]:
    calls = {item.call_id: item for item in transcripts}
    drafts = _objection_drafts(objections, rebuttals, calls) + _competitor_drafts(
        mentions, rebuttals, calls
    )
    baseline = _load_baseline(root / "data" / "battlecards" / "baseline")
    history_path = out_dir / "battlecards" / "history.json"
    history = _load_history(history_path)
    cards: list[Battlecard] = []
    diffs: list[CardDiff] = []
    for draft in drafts:
        digest = _hash(draft.body)
        prior = history.get(draft.key)
        if prior and prior["content_hash"] == digest:
            version = int(prior["version"])
        elif prior:
            version = int(prior["version"]) + 1
        elif draft.key in baseline:
            version = int(baseline[draft.key]["version"]) + 1
        else:
            version = 1
        markdown = f"Version: {version}\nContent-Hash: {digest[:12]}\n\n{draft.body}"
        history[draft.key] = {
            "version": version,
            "content_hash": digest,
            "markdown": markdown,
        }
        cards.append(
            Battlecard(
                key=draft.key,
                kind=draft.kind,  # type: ignore[arg-type]
                title=draft.title,
                version=version,
                content_hash=digest,
                markdown=markdown,
                proven=draft.proven,
                cautionary=draft.cautionary,
                mentions=draft.mentions,
            )
        )
        if draft.key in baseline and baseline[draft.key]["text"].strip() != markdown.strip():
            diff = "".join(
                difflib.unified_diff(
                    baseline[draft.key]["text"].splitlines(keepends=True),
                    markdown.splitlines(keepends=True),
                    fromfile=f"{draft.key} v{baseline[draft.key]['version']}",
                    tofile=f"{draft.key} v{version}",
                )
            )
            if diff:
                diffs.append(
                    CardDiff(
                        key=draft.key,
                        from_version=int(baseline[draft.key]["version"]),
                        to_version=version,
                        diff=diff,
                    )
                )
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return cards, diffs
