"""Talk-track math and the objection-handling rubric.

Talk ratio, questions, monologue length, and next-step are counted from timestamps
and the words on the page. The rubric scores the rebuttal that followed an objection.
A calibration file checks that score against a human label.
"""

from __future__ import annotations

import json
from pathlib import Path

from keel.llm.mock import NEXT_STEP, technique_of
from keel.models import (
    CallScorecard,
    ObjectionScore,
    PublishedObjection,
    PublishedRebuttal,
    RepRollup,
    Transcript,
    Utterance,
)

PROOF = {"roi_proof", "customer_proof", "security_proof", "timeline_proof", "pilot_offer"}

_FLOORS = {
    "acknowledge_only": 2,
    "generic": 2,
    "feature_dump": 2,
    "discount": 2,
    "question": 3,
    "roi_proof": 4,
    "customer_proof": 4,
    "security_proof": 4,
    "timeline_proof": 4,
    "pilot_offer": 4,
}


def rubric_score(technique: str, text: str | None, latency_sec: float | None) -> int:
    if text is None or technique == "none":
        return 1
    score = _FLOORS.get(technique, 2)
    if technique in PROOF and "?" in text:
        score += 1
    if technique == "discount":
        # A discount caps the score even when the same sentence also contains proof.
        score = 2
    if latency_sec is not None and latency_sec > 150:
        score -= 1
    return max(1, min(5, score))


def _seconds(utterances: list[Utterance], role: str) -> float:
    return sum(max(0.0, item.end_sec - item.start_sec) for item in utterances if item.role == role)


def longest_monologue(utterances: list[Utterance], role: str) -> float:
    best = 0.0
    run_start: float | None = None
    run_end: float | None = None
    previous: str | None = None
    for utterance in utterances:
        if utterance.role == role and previous == role and run_start is not None:
            run_end = utterance.end_sec
        elif utterance.role == role:
            if run_start is not None and run_end is not None:
                best = max(best, run_end - run_start)
            run_start = utterance.start_sec
            run_end = utterance.end_sec
        else:
            if run_start is not None and run_end is not None and previous == role:
                best = max(best, run_end - run_start)
            run_start = None
            run_end = None
        previous = utterance.role
    if run_start is not None and run_end is not None and previous == role:
        best = max(best, run_end - run_start)
    return best


def next_step_quote(utterances: list[Utterance]) -> str | None:
    for utterance in utterances:
        if utterance.role == "rep" and NEXT_STEP.search(utterance.text):
            return utterance.text
    return None


def score_call(
    transcript: Transcript,
    objections: list[PublishedObjection],
    rebuttals: list[PublishedRebuttal],
) -> CallScorecard:
    rep_seconds = _seconds(transcript.utterances, "rep")
    prospect_seconds = _seconds(transcript.utterances, "prospect")
    total = rep_seconds + prospect_seconds
    ratio = rep_seconds / total if total else 0.0
    questions = sum(
        utterance.text.count("?") for utterance in transcript.utterances if utterance.role == "rep"
    )
    step = next_step_quote(transcript.utterances)
    scores: list[ObjectionScore] = []
    for objection in objections:
        match = next(
            (item for item in rebuttals if item.objection_quote == objection.verbatim_quote),
            None,
        )
        if match is None:
            scores.append(
                ObjectionScore(
                    category=objection.category,
                    quote=objection.verbatim_quote,
                    technique="none",
                    rubric_score=1,
                )
            )
            continue
        scores.append(
            ObjectionScore(
                category=objection.category,
                quote=objection.verbatim_quote,
                technique=match.technique,
                rubric_score=match.rubric_score,
            )
        )
    handling = sum(item.rubric_score for item in scores) / len(scores) if scores else None
    return CallScorecard(
        call_id=transcript.call_id,
        rep_name=transcript.rep_name,
        prospect_company=transcript.prospect_company,
        outcome=transcript.outcome,
        talk_ratio_rep=ratio,
        rep_seconds=rep_seconds,
        prospect_seconds=prospect_seconds,
        questions_asked=questions,
        longest_monologue_sec=longest_monologue(transcript.utterances, "rep"),
        next_step_set=step is not None,
        next_step_quote=step,
        handling_score=handling,
        objection_scores=scores,
    )


def rollup_reps(scorecards: list[CallScorecard]) -> list[RepRollup]:
    names = sorted({card.rep_name for card in scorecards})
    rows: list[RepRollup] = []
    for name in names:
        cards = [card for card in scorecards if card.rep_name == name]
        closed = [card for card in cards if card.outcome in {"won", "lost"}]
        wins = sum(1 for card in closed if card.outcome == "won")
        losses = sum(1 for card in closed if card.outcome == "lost")
        handling_values = [card.handling_score for card in cards if card.handling_score is not None]
        rows.append(
            RepRollup(
                rep_name=name,
                calls=len(cards),
                closed_wins=wins,
                closed_losses=losses,
                closed_win_rate=(wins / len(closed)) if closed else None,
                avg_talk_ratio=sum(card.talk_ratio_rep for card in cards) / len(cards),
                avg_questions=sum(card.questions_asked for card in cards) / len(cards),
                avg_monologue_sec=sum(card.longest_monologue_sec for card in cards) / len(cards),
                next_step_rate=sum(1 for card in cards if card.next_step_set) / len(cards),
                avg_handling=(sum(handling_values) / len(handling_values))
                if handling_values
                else None,
            )
        )
    return rows


def rubric_mae(path: Path) -> tuple[float, int]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors: list[float] = []
    for case in payload["cases"]:
        text = case["text"]
        latency = case.get("latency_sec")
        if text is None:
            predicted = rubric_score("none", None, latency)
        else:
            predicted = rubric_score(technique_of(text), text, latency)
        errors.append(abs(predicted - int(case["human_score"])))
    if not errors:
        return 0.0, 0
    return sum(errors) / len(errors), len(errors)
