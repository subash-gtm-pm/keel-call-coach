"""Labeled-fixture evaluation."""

from __future__ import annotations

from keel.config import Settings
from keel.extract.grounding import normalize
from keel.models import EvalReport, GapItem, PublishedMention, PublishedObjection
from keel.synthetic.corpus import gold_mentions, gold_objections


def _f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def _rates(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    return precision, recall, _f1(precision, recall)


def _note(quote: str) -> str:
    if "new screen" in quote:
        return (
            "Change-management wording. The mock extractor has no cue for a new screen "
            "in peak season, so this labeled objection is a recall miss."
        )
    if "warehouse" in quote.lower():
        return (
            "The Northbind warehouse is a facility, not the vendor. "
            "Raw extraction flags the word. Battlecards suppress it."
        )
    return "No labeled match."


def _match(predicted: list[dict], gold: list[dict], fields: tuple[str, ...]):
    used: set[int] = set()
    false_pos: list[dict] = []
    for pred in predicted:
        found = None
        for index, item in enumerate(gold):
            if index in used:
                continue
            if all(pred[field] == item[field] for field in fields):
                found = index
                break
        if found is None:
            false_pos.append(pred)
        else:
            used.add(found)
    false_neg = [item for index, item in enumerate(gold) if index not in used]
    return len(used), false_pos, false_neg


def _objection_key(row: dict) -> dict:
    return {
        "call_id": row["call_id"],
        "category": row["category"],
        "quote": normalize(row["verbatim_quote"]),
        "verbatim_quote": row["verbatim_quote"],
        "speaker": row.get("speaker", ""),
    }


def _mention_key(row: dict) -> dict:
    return {
        "call_id": row["call_id"],
        "category": row["competitor"],
        "quote": normalize(row["verbatim_quote"]),
        "verbatim_quote": row["verbatim_quote"],
        "speaker": row.get("speaker", ""),
        "competitor": row["competitor"],
    }


def evaluate(
    objections: list[PublishedObjection],
    mentions: list[PublishedMention],
    *,
    raw_items: int,
    grounded_raw_items: int,
    rejected_ungrounded: int,
    emitted_grounding_rate: float,
    rubric_mae: float,
    rubric_n: int,
    settings: Settings,
) -> EvalReport:
    pred_obj = [_objection_key(item.model_dump()) for item in objections]
    gold_obj = [_objection_key(item) for item in gold_objections()]
    obj_tp, obj_fp, obj_fn = _match(pred_obj, gold_obj, ("call_id", "category", "quote"))
    obj_p, obj_r, obj_f = _rates(obj_tp, len(obj_fp), len(obj_fn))

    pred_mentions = [_mention_key(item.model_dump()) for item in mentions]
    gold_m = [_mention_key(item) for item in gold_mentions()]
    men_tp, men_fp, men_fn = _match(pred_mentions, gold_m, ("call_id", "category", "quote"))
    men_p, men_r, _men_f = _rates(men_tp, len(men_fp), len(men_fn))

    pre_gate = grounded_raw_items / raw_items if raw_items else 1.0
    post_gate = emitted_grounding_rate

    failures: list[str] = []
    if obj_p < settings.min_precision:
        failures.append(f"objection precision {obj_p:.3f} < {settings.min_precision:.3f}")
    if obj_r < settings.min_recall:
        failures.append(f"objection recall {obj_r:.3f} < {settings.min_recall:.3f}")
    if post_gate < settings.min_grounding:
        failures.append(f"emitted grounding {post_gate:.3f} < {settings.min_grounding:.3f}")
    if rubric_mae > settings.max_rubric_mae:
        failures.append(f"rubric MAE {rubric_mae:.3f} > {settings.max_rubric_mae:.3f}")

    def gaps(rows: list[dict], kind: str) -> list[GapItem]:
        return [
            GapItem(
                call_id=row["call_id"],
                category=row.get("category") or row.get("competitor", ""),
                verbatim_quote=row["verbatim_quote"],
                speaker=row.get("speaker", ""),
                note=_note(row["verbatim_quote"]),
            )
            for row in rows
        ]

    return EvalReport(
        objection_precision=obj_p,
        objection_recall=obj_r,
        objection_f1=obj_f,
        objection_tp=obj_tp,
        objection_fp=len(obj_fp),
        objection_fn=len(obj_fn),
        mention_precision=men_p,
        mention_recall=men_r,
        mention_tp=men_tp,
        mention_fp=len(men_fp),
        mention_fn=len(men_fn),
        emitted_grounding_rate=post_gate,
        pre_gate_grounding_rate=pre_gate,
        rejected_ungrounded=rejected_ungrounded,
        raw_items=raw_items,
        grounded_raw_items=grounded_raw_items,
        rubric_mae=rubric_mae,
        rubric_n=rubric_n,
        gate_pass=not failures,
        gate_failures=failures,
        false_negatives=gaps(obj_fn, "fn"),
        false_positives=gaps(obj_fp, "fp"),
        mention_false_positives=gaps(men_fp, "mention-fp"),
        thresholds={
            "min_precision": settings.min_precision,
            "min_recall": settings.min_recall,
            "min_grounding": settings.min_grounding,
            "max_rubric_mae": settings.max_rubric_mae,
        },
    )
