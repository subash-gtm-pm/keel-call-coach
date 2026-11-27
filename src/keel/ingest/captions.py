"""Chorus-style WebVTT and generic SRT, with a JSON sidecar for speakers and CRM."""

from __future__ import annotations

import json
import re
from pathlib import Path

from keel.constants import DISCLAIMER
from keel.models import Transcript, Utterance

_TIME = re.compile(
    r"(?P<start>\d{2}:\d{2}:\d{2}[.,]\d{3})\s+-->\s+(?P<end>\d{2}:\d{2}:\d{2}[.,]\d{3})"
)


def _to_seconds(stamp: str) -> float:
    stamp = stamp.replace(",", ".")
    hours, minutes, rest = stamp.split(":")
    seconds, millis = rest.split(".")
    total_ms = int(hours) * 3_600_000 + int(minutes) * 60_000 + int(seconds) * 1000 + int(millis)
    return total_ms / 1000.0


def parse_cues(text: str) -> list[tuple[float, float, str]]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues: list[tuple[float, float, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line or line == "WEBVTT" or line.startswith("NOTE") or line.startswith("STYLE"):
            if line.startswith("NOTE") or line.startswith("STYLE"):
                index += 1
                while index < len(lines) and lines[index].strip():
                    index += 1
            index += 1
            continue
        match = _TIME.search(line)
        if not match and index + 1 < len(lines):
            match = _TIME.search(lines[index + 1].strip())
            if match:
                index += 1
                line = lines[index].strip()
                match = _TIME.search(line)
        if not match:
            index += 1
            continue
        start = _to_seconds(match.group("start"))
        end = _to_seconds(match.group("end"))
        index += 1
        body: list[str] = []
        while index < len(lines) and lines[index].strip():
            body.append(lines[index].strip())
            index += 1
        if body:
            cues.append((start, end, " ".join(body)))
        index += 1
    return cues


def _split_speaker(body: str, speakers: dict) -> tuple[str, str, str, str]:
    if ":" in body:
        label, text = body.split(":", 1)
        label = label.strip()
        text = text.strip()
    else:
        label, text = "Unknown", body.strip()
    meta = speakers.get(label) or {}
    name = meta.get("name") or label
    role = meta.get("role") or "unknown"
    speaker_id = meta.get("id") or label
    return str(speaker_id), str(name), str(role), text


def load_caption(path: Path, source: str | None = None) -> Transcript:
    meta_path = path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    speakers = meta.get("speakers") or {}
    cues = parse_cues(path.read_text(encoding="utf-8"))
    utterances: list[Utterance] = []
    for start, end, body in cues:
        speaker_id, name, role, text = _split_speaker(body, speakers)
        utterances.append(
            Utterance(
                speaker_id=str(speaker_id),
                speaker_name=name,
                role=role,  # type: ignore[arg-type]
                start_sec=start,
                end_sec=end,
                text=text,
            )
        )
    resolved_source = (
        source or meta.get("source") or ("srt" if path.suffix.lower() == ".srt" else "vtt")
    )
    if resolved_source not in {"chorus", "vtt", "srt"}:
        resolved_source = "vtt"
    rep = meta.get("rep_name") or next(
        (u.speaker_name for u in utterances if u.role == "rep"), "Unknown rep"
    )
    prospect = meta.get("prospect_name") or next(
        (u.speaker_name for u in utterances if u.role == "prospect"), "Unknown buyer"
    )
    return Transcript(
        call_id=str(meta.get("call_id") or path.stem),
        source=resolved_source,  # type: ignore[arg-type]
        title=meta.get("title") or path.stem,
        started_at=meta.get("started_at") or "",
        synthetic=bool(meta.get("synthetic", True)),
        disclaimer=meta.get("disclaimer") or DISCLAIMER,
        rep_name=rep,
        prospect_name=prospect,
        prospect_company=meta.get("prospect_company") or "Unknown company",
        outcome=meta.get("outcome") or "open",
        amount=meta.get("amount"),
        utterances=utterances,
    )


def load_path(path: Path) -> Transcript:
    suffix = path.suffix.lower()
    if suffix == ".json" and not path.name.endswith(".meta.json"):
        from keel.ingest.gong import load_gong

        return load_gong(path)
    if suffix == ".vtt":
        return load_caption(path)
    if suffix == ".srt":
        return load_caption(path, source="srt")
    raise ValueError(f"Unsupported transcript file: {path}")


def discover(directory: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in ("*.json", "*.vtt", "*.srt"):
        for path in directory.rglob(pattern):
            if path.name.endswith(".meta.json"):
                continue
            files.append(path)
    return sorted(files, key=lambda item: item.stem)
