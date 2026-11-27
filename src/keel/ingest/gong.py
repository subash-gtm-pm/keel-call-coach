"""Gong call-transcript JSON."""

from __future__ import annotations

import json
from pathlib import Path

from keel.constants import DISCLAIMER
from keel.models import Transcript, Utterance


def load_gong(path: Path) -> Transcript:
    payload = json.loads(path.read_text(encoding="utf-8"))
    parties = {}
    for party in payload.get("parties", []):
        speaker_id = party.get("speakerId") or party.get("id")
        parties[speaker_id] = party
    meta = payload.get("metaData") or {}
    deal = meta.get("deal") or {}
    utterances: list[Utterance] = []
    for block in payload.get("transcript", []):
        speaker_id = block.get("speakerId")
        party = parties.get(speaker_id, {})
        affiliation = (party.get("affiliation") or "").lower()
        if affiliation == "internal":
            role = "rep"
        elif affiliation == "external":
            role = "prospect"
        else:
            role = "unknown"
        name = party.get("name") or speaker_id or "Unknown"
        for sentence in block.get("sentences", []):
            utterances.append(
                Utterance(
                    speaker_id=str(speaker_id),
                    speaker_name=name,
                    role=role,  # type: ignore[arg-type]
                    start_sec=float(sentence["start"]) / 1000.0,
                    end_sec=float(sentence["end"]) / 1000.0,
                    text=sentence["text"],
                )
            )
    rep = next((u.speaker_name for u in utterances if u.role == "rep"), "Unknown rep")
    prospect = next((u.speaker_name for u in utterances if u.role == "prospect"), "Unknown buyer")
    outcome = deal.get("outcome") or "open"
    return Transcript(
        call_id=str(payload.get("callId") or meta.get("id") or path.stem),
        source="gong",
        title=meta.get("title") or path.stem,
        started_at=meta.get("started") or "",
        synthetic=bool(payload.get("synthetic", True)),
        disclaimer=payload.get("disclaimer") or DISCLAIMER,
        rep_name=rep,
        prospect_name=prospect,
        prospect_company=deal.get("name") or "Unknown company",
        outcome=outcome,
        amount=deal.get("amount"),
        utterances=utterances,
    )
