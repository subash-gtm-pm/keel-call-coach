"""Weekly Slack digest. Mock mode returns the webhook payload and does not post it."""

from __future__ import annotations

from datetime import datetime

import httpx

from keel.constants import DISCLAIMER
from keel.models import CallScorecard, PairStat, RepRollup, SlackDigest
from keel.textutil import pct


class SlackError(RuntimeError):
    pass


def week_ending(started_at: list[str]) -> str:
    stamps = [datetime.fromisoformat(value.replace("Z", "+00:00")) for value in started_at if value]
    if not stamps:
        return "unknown"
    return max(stamps).date().isoformat()


def build_payload(
    *,
    week: str,
    reps: list[RepRollup],
    pairs: list[PairStat],
    rejected: int,
    objection_recall: float,
    objection_precision: float,
    handling_lift: float | None,
) -> dict:
    coach = [rep for rep in reps if rep.avg_handling is not None and rep.avg_handling < 3]
    coach_line = (
        ", ".join(f"{rep.rep_name} (handling {rep.avg_handling:.1f})" for rep in coach) or "none"
    )
    pair_lines = []
    for pair in pairs[:5]:
        pair_lines.append(
            f"• {pair.category} + {pair.technique}: {pct(pair.closed_win_rate)} "
            f"closed ({pair.wins} won / {pair.losses} lost)"
        )
    if not pair_lines:
        pair_lines.append("• No closed pairs.")
    text = "\n".join(
        [
            f"*Keel weekly digest* — week ending {week}",
            DISCLAIMER,
            "",
            f"Objection extraction on the labeled book: precision {pct(objection_precision)} · "
            f"recall {pct(objection_recall)}.",
            f"Ungrounded items rejected before publish: {rejected}.",
            f"Closed-won lift, handling score ≥ 4 versus ≤ 2: {pct(handling_lift)}.",
            "",
            "*Objection / rebuttal pairs*",
            *pair_lines,
            "",
            f"*Reps under a 3.0 handling score:* {coach_line}.",
            "Battlecards in the sales wiki were upserted by key. Proven lines are won-call quotes only.",
        ]
    )
    return {"text": text}


def deliver(payload: dict, mode: str, webhook_url: str, week: str) -> SlackDigest:
    if mode == "mock":
        return SlackDigest(mode="mock", week_ending=week, payload=payload)
    if mode != "live":
        raise SlackError(f"Unknown KEEL_SLACK_MODE={mode!r}. Use mock or live.")
    if not webhook_url:
        raise SlackError("SLACK_WEBHOOK_URL is not set.")
    response = httpx.post(webhook_url, json=payload, timeout=20)
    response.raise_for_status()
    return SlackDigest(mode="live", week_ending=week, payload=payload)


def coach_names(scorecards: list[CallScorecard]) -> list[str]:
    weak = sorted({card.rep_name for card in scorecards if (card.handling_score or 0) <= 2})
    return weak
