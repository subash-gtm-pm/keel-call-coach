"""Serialize the synthetic book to Gong JSON, Chorus VTT, and SRT."""

from __future__ import annotations

import json
from pathlib import Path

from keel.constants import DISCLAIMER
from keel.synthetic.corpus import BOOK, CallSpec, gold_mentions, gold_objections
from keel.textutil import slug


def _ms(seconds: float) -> int:
    return int(round(seconds * 1000))


def _stamp(seconds: float, sep: str) -> str:
    total = _ms(seconds)
    hours, total = divmod(total, 3_600_000)
    minutes, total = divmod(total, 60_000)
    secs, millis = divmod(total, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{millis:03d}"


def _dump(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _gong(call: CallSpec) -> dict:
    blocks: list[dict] = []
    for turn in call.turns:
        speaker_id = "rep" if turn.role == "rep" else "prospect"
        sentence = {"start": _ms(turn.start), "end": _ms(turn.end), "text": turn.text}
        if blocks and blocks[-1]["speakerId"] == speaker_id:
            blocks[-1]["sentences"].append(sentence)
        else:
            blocks.append({"speakerId": speaker_id, "topic": None, "sentences": [sentence]})
    stage = {"won": "Closed Won", "lost": "Closed Lost", "stalled": "Stalled"}.get(
        call.outcome, call.outcome.title()
    )
    return {
        "callId": call.call_id,
        "synthetic": True,
        "disclaimer": DISCLAIMER,
        "metaData": {
            "id": call.call_id,
            "title": call.title,
            "started": call.started_at,
            "duration": _ms(call.turns[-1].end) // 1000,
            "primaryUserId": slug(call.rep_name),
            "direction": "Conference",
            "scope": "External",
            "purpose": "Sales",
            "deal": {
                "id": f"deal-{slug(call.prospect_company)}",
                "name": call.prospect_company,
                "stage": stage,
                "outcome": call.outcome,
                "amount": call.amount,
            },
        },
        "parties": [
            {
                "id": "rep",
                "speakerId": "rep",
                "name": call.rep_name,
                "emailAddress": f"{slug(call.rep_name)}@halcyonroute.example",
                "affiliation": "Internal",
                "title": "Account Executive",
            },
            {
                "id": "prospect",
                "speakerId": "prospect",
                "name": call.prospect_name,
                "emailAddress": f"{slug(call.prospect_name)}@buyer.example",
                "affiliation": "External",
                "title": "Buyer",
            },
        ],
        "transcript": blocks,
    }


def _meta(call: CallSpec, speakers: dict) -> dict:
    return {
        "synthetic": True,
        "disclaimer": DISCLAIMER,
        "source": call.source,
        "call_id": call.call_id,
        "title": call.title,
        "started_at": call.started_at,
        "rep_name": call.rep_name,
        "prospect_name": call.prospect_name,
        "prospect_company": call.prospect_company,
        "outcome": call.outcome,
        "amount": call.amount,
        "speakers": speakers,
    }


def _speakers(call: CallSpec) -> dict:
    if call.diarized:
        return {
            "Speaker 1": {"id": "rep", "name": call.rep_name, "role": "rep"},
            "Speaker 2": {"id": "prospect", "name": call.prospect_name, "role": "prospect"},
        }
    return {
        call.rep_name: {"id": "rep", "name": call.rep_name, "role": "rep"},
        call.prospect_name: {"id": "prospect", "name": call.prospect_name, "role": "prospect"},
    }


def _label(call: CallSpec, role: str) -> str:
    if call.diarized:
        return "Speaker 1" if role == "rep" else "Speaker 2"
    return call.rep_name if role == "rep" else call.prospect_name


def _caption(call: CallSpec, sep: str) -> str:
    lines = ["WEBVTT", "", "NOTE", DISCLAIMER, ""]
    if sep == ",":
        lines = []
    for index, turn in enumerate(call.turns, start=1):
        lines.append(str(index))
        lines.append(f"{_stamp(turn.start, sep)} --> {_stamp(turn.end, sep)}")
        lines.append(f"{_label(call, turn.role)}: {turn.text}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def export_corpus(dest: Path, gold_path: Path | None = None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for call in BOOK:
        if call.source == "gong":
            _dump(dest / "gong" / f"{call.call_id}.json", _gong(call))
            continue
        folder = "chorus" if call.source == "chorus" else "srt"
        suffix = ".vtt" if call.source == "chorus" else ".srt"
        sep = "." if suffix == ".vtt" else ","
        target = dest / folder / f"{call.call_id}{suffix}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_caption(call, sep), encoding="utf-8")
        _dump(target.with_suffix(".meta.json"), _meta(call, _speakers(call)))
    if gold_path is not None:
        _dump(
            gold_path,
            {
                "synthetic": True,
                "disclaimer": DISCLAIMER,
                "objections": gold_objections(),
                "competitor_mentions": gold_mentions(),
            },
        )
