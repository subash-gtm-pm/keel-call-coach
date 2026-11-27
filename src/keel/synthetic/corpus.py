"""Hand-labeled synthetic book for Halcyon Route.

Gold objections are turn indexes chosen by hand. Gold competitor mentions are every
whole-word competitor hit except the Northbind warehouse, which is a facility.
The extractor does not import this module.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from keel.constants import DISCLAIMER
from keel.lexicon import competitor_names

_FACILITY = re.compile(r"\bNorthbind\s+warehouse\b", re.I)


@dataclass(frozen=True)
class Turn:
    role: str
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class CallSpec:
    call_id: str
    source: str
    title: str
    started_at: str
    rep_name: str
    prospect_name: str
    prospect_company: str
    outcome: str
    amount: int
    diarized: bool
    turns: tuple[Turn, ...]
    objection_labels: tuple[tuple[int, str], ...]


def _turns(rows: list[tuple[str, float, float, str]]) -> tuple[Turn, ...]:
    return tuple(Turn(role, start, end, text) for role, start, end, text in rows)


BOOK: tuple[CallSpec, ...] = (
    CallSpec(
        call_id="hl-001",
        source="gong",
        title="Halcyon Route // Brightpath Logistics — price and Northbind",
        started_at="2026-09-03T15:00:00+00:00",
        rep_name="Maya Chen",
        prospect_name="Sam Rivera",
        prospect_company="Brightpath Logistics",
        outcome="won",
        amount=48000,
        diarized=False,
        objection_labels=((3, "pricing"), (5, "competitor")),
        turns=_turns(
            [
                ("rep", 2.0, 7.0, "Thanks for the time, Sam. What broke in dispatch this quarter?"),
                (
                    "prospect",
                    7.5,
                    16.0,
                    "Drivers wait on the yard and the overtime bill is the part my VP sees.",
                ),
                ("rep", 16.5, 22.0, "How many loads sit more than an hour?"),
                (
                    "prospect",
                    22.5,
                    34.0,
                    "About thirty a week. The license is too expensive for a team our size.",
                ),
                (
                    "rep",
                    34.5,
                    44.5,
                    "Teams your size usually see payback in two quarters because dispatch queue time drops by about a third. Would that overtime line be the number you would take to your VP?",
                ),
                (
                    "prospect",
                    45.0,
                    56.0,
                    "We already run Northbind and ripping it out feels risky.",
                ),
                (
                    "rep",
                    56.5,
                    66.5,
                    "A freight operator we onboarded kept Northbind for payroll and moved only dispatch. I will send that one-page migration note and we can walk your ops lead through it Thursday.",
                ),
                ("prospect", 67.0, 74.0, "Thursday works if you send the note first."),
                ("rep", 74.5, 80.0, "I will send the note today. That is the next step."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-002",
        source="gong",
        title="Halcyon Route // Northglass Clinics — budget",
        started_at="2026-09-10T15:00:00+00:00",
        rep_name="Jordan Hale",
        prospect_name="Robin Patel",
        prospect_company="Northglass Clinics",
        outcome="lost",
        amount=36000,
        diarized=False,
        objection_labels=((3, "pricing"),),
        turns=_turns(
            [
                (
                    "rep",
                    1.0,
                    8.0,
                    "Robin, I can walk you through Halcyon Route from the top. Does that work?",
                ),
                (
                    "prospect",
                    8.5,
                    16.0,
                    "We have twelve clinics and the front desk is drowning in phone volume.",
                ),
                (
                    "rep",
                    16.5,
                    40.0,
                    "Halcyon Route started in freight yards and the same queue problem shows up in clinics. I can keep going through the story of how the product was built and why the founders cared about wait time.",
                ),
                (
                    "prospect",
                    40.5,
                    50.0,
                    "This price is coming in well over our budget for the year.",
                ),
                ("rep", 50.5, 56.0, "I hear you, it is a lot."),
                ("prospect", 56.5, 64.0, "I need to get back to the floor."),
                ("rep", 64.5, 72.0, "Happy to pick it up another week if you want."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-003",
        source="gong",
        title="Halcyon Route // Kite & Co. — Northbind displacement",
        started_at="2026-09-17T16:00:00+00:00",
        rep_name="Priya Shah",
        prospect_name="Quinn Adler",
        prospect_company="Kite & Co.",
        outcome="won",
        amount=54000,
        diarized=False,
        objection_labels=((2, "competitor"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Quinn, where does a load lose time today?"),
                (
                    "prospect",
                    6.5,
                    14.0,
                    "Yard checks. Dispatchers retype the same trailer into two tools.",
                ),
                (
                    "prospect",
                    14.5,
                    26.0,
                    "Northbind already covers dispatch, so I am not sure this is different.",
                ),
                (
                    "rep",
                    26.5,
                    38.0,
                    "A grocery customer kept Northbind for finance and moved yard checks to us in three weeks. Which Northbind screen do your dispatchers actually live in?",
                ),
                ("prospect", 38.5, 46.0, "The yard board. That is the one they trust."),
                (
                    "rep",
                    46.5,
                    54.0,
                    "I will send the screen list after this call. That is the next step.",
                ),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-004",
        source="gong",
        title="Halcyon Route // Feldspan Manufacturing — Northbind switch",
        started_at="2026-09-24T15:30:00+00:00",
        rep_name="Alex Okonkwo",
        prospect_name="Morgan Ellis",
        prospect_company="Feldspan Manufacturing",
        outcome="lost",
        amount=27000,
        diarized=False,
        objection_labels=((0, "competitor"), (2, "change_management")),
        turns=_turns(
            [
                (
                    "prospect",
                    2.0,
                    12.0,
                    "Switching off Northbind would take a quarter we do not have.",
                ),
                (
                    "rep",
                    12.5,
                    80.0,
                    "We also have a dispatch module, a yard module, a driver module, and a reporting module that covers the same screens. I can keep going through the feature list if that helps you compare every screen.",
                ),
                (
                    "prospect",
                    80.5,
                    92.0,
                    "The dispatch leads will hate a new screen in the middle of peak season.",
                ),
                (
                    "rep",
                    92.5,
                    130.0,
                    "Let me walk the interface from the login through the yard board and then the driver view and then the reports, because once you see the whole tour I think the concern goes away.",
                ),
                ("prospect", 130.5, 138.0, "I have a shift change. I should go."),
                ("rep", 138.5, 146.0, "I can keep the tour going next time we get a window."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-005",
        source="chorus",
        title="Halcyon Route // Marrow & Finch — security review",
        started_at="2026-10-01T14:00:00+00:00",
        rep_name="Maya Chen",
        prospect_name="Avery Cole",
        prospect_company="Marrow & Finch Credit Union",
        outcome="won",
        amount=61000,
        diarized=False,
        objection_labels=((1, "security"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Avery, what will your security reviewer ask first?"),
                (
                    "prospect",
                    6.5,
                    18.0,
                    "Our security team will block this without a SOC 2 report.",
                ),
                (
                    "rep",
                    18.5,
                    30.0,
                    "We can send the SOC 2 type II packet and the encryption overview today. Would your security reviewer join a twenty-minute call this week?",
                ),
                (
                    "prospect",
                    30.5,
                    48.0,
                    "If your security reviewer needs a contact, use avery.cole@marrowfinch.example or (415) 555-0199. Mail the packet to 400 Market Street. Our legacy id was 219-09-1847. Ignore the test card 4111 1111 1111 1111 on the old form, and do not allow 203.0.113.10.",
                ),
                (
                    "rep",
                    48.5,
                    56.0,
                    "I will send the security packet today. That is the next step.",
                ),
                ("prospect", 56.5, 62.0, "Send it and we can look next Tuesday."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-006",
        source="chorus",
        title="Halcyon Route // Sable Freight — Salesforce",
        started_at="2026-10-08T15:00:00+00:00",
        rep_name="Jordan Hale",
        prospect_name="Reese Dalton",
        prospect_company="Sable Freight",
        outcome="won",
        amount=42000,
        diarized=False,
        objection_labels=((1, "integration"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Reese, what has to be true to run a pilot on one lane?"),
                (
                    "prospect",
                    6.5,
                    16.0,
                    "Will it integrate with Salesforce, or is that another project?",
                ),
                (
                    "rep",
                    16.5,
                    28.0,
                    "The Salesforce sync is a standard connector and most teams turn it on in week two. What objects would we need on day one?",
                ),
                (
                    "prospect",
                    28.5,
                    40.0,
                    "Accounts and the load object. The Northbind warehouse opens in March, which is unrelated to software.",
                ),
                (
                    "rep",
                    40.5,
                    50.0,
                    "Then we scope those two objects. I will send the field map and we can review it Tuesday.",
                ),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-007",
        source="chorus",
        title="Halcyon Route // Cinder Street Hotels — implementation",
        started_at="2026-10-15T17:00:00+00:00",
        rep_name="Priya Shah",
        prospect_name="Jamie Ortiz",
        prospect_company="Cinder Street Hotels",
        outcome="won",
        amount=39000,
        diarized=False,
        objection_labels=((1, "implementation"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Jamie, which property would feel a new check-in flow first?"),
                (
                    "prospect",
                    6.5,
                    18.0,
                    "How long does implementation take? We cannot afford a six-month project.",
                ),
                (
                    "rep",
                    18.5,
                    30.0,
                    "A hotel group your size went live in five weeks, not six months. Should we scope a pilot on one property?",
                ),
                (
                    "prospect",
                    30.5,
                    38.0,
                    "The airport hotel. That one is loud enough to learn from.",
                ),
                (
                    "rep",
                    38.5,
                    46.0,
                    "I will send a one-property pilot scope. That is the next step.",
                ),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-008",
        source="chorus",
        title="Halcyon Route // Halden Public Works — authority",
        started_at="2026-10-22T15:00:00+00:00",
        rep_name="Alex Okonkwo",
        prospect_name="Drew Salas",
        prospect_company="Halden Public Works",
        outcome="stalled",
        amount=22000,
        diarized=True,
        objection_labels=((0, "authority"),),
        turns=_turns(
            [
                (
                    "prospect",
                    1.0,
                    12.0,
                    "I cannot approve this. Procurement and my director have to sign.",
                ),
                (
                    "rep",
                    12.5,
                    78.0,
                    "Let me walk you through the whole platform from the beginning. We also have a dispatch module and a reporting module and I think if I keep explaining you will see the value for a public works yard.",
                ),
                ("prospect", 78.5, 86.0, "My director is out until the budget hearing."),
                (
                    "rep",
                    86.5,
                    108.0,
                    "I can keep going through the module list while we wait, or I can talk about the reporting module in more detail.",
                ),
                ("prospect", 108.5, 116.0, "Please send something short I can forward."),
                ("rep", 116.5, 124.0, "I will talk through it when your director is back."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-009",
        source="srt",
        title="Halcyon Route // Quarry Retail — Copperlane sticker",
        started_at="2026-10-29T15:00:00+00:00",
        rep_name="Maya Chen",
        prospect_name="Casey Nguyen",
        prospect_company="Quarry Retail Group",
        outcome="lost",
        amount=70000,
        diarized=False,
        objection_labels=((1, "pricing"),),
        turns=_turns(
            [
                ("rep", 1.0, 7.0, "Casey, what did finance already reject this quarter?"),
                (
                    "prospect",
                    7.5,
                    18.0,
                    "Copperlane's bundle looks cheaper on the sticker price.",
                ),
                (
                    "rep",
                    18.5,
                    32.0,
                    "The sticker gap closes when you add the overtime you already pay. Payback on the last retail rollout was two quarters. Which line item would your CFO want beside that sticker?",
                ),
                (
                    "prospect",
                    32.5,
                    42.0,
                    "The CFO already told me to pause new tools. I am still willing to look.",
                ),
                ("rep", 42.5, 50.0, "I will send the CFO one-pager today. That is the next step."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-010",
        source="srt",
        title="Halcyon Route // Bramble Foods — Millform price",
        started_at="2026-11-05T16:00:00+00:00",
        rep_name="Jordan Hale",
        prospect_name="Parker Brooks",
        prospect_company="Bramble Foods",
        outcome="lost",
        amount=31000,
        diarized=False,
        objection_labels=((3, "pricing"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Parker, how are you covering the holiday surge?"),
                (
                    "prospect",
                    6.5,
                    16.0,
                    "Northbind renewal is too expensive, which is why I took this call.",
                ),
                ("rep", 16.5, 24.0, "That renewal pain is a fair reason to look."),
                (
                    "prospect",
                    24.5,
                    36.0,
                    "Millform's price is cheaper and our CFO will ask why we would pay more.",
                ),
                (
                    "rep",
                    36.5,
                    46.0,
                    "We can come down ten percent if that helps you match the price.",
                ),
                ("prospect", 46.5, 54.0, "I will tell the CFO you can discount."),
                ("rep", 54.5, 60.0, "Let me know what the CFO says."),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-011",
        source="srt",
        title="Halcyon Route // Ivy Ridge Schools — timing",
        started_at="2026-11-12T15:00:00+00:00",
        rep_name="Priya Shah",
        prospect_name="Rowan Blake",
        prospect_company="Ivy Ridge Schools",
        outcome="won",
        amount=28000,
        diarized=False,
        objection_labels=((1, "timing"),),
        turns=_turns(
            [
                ("rep", 1.0, 6.0, "Rowan, what happens if this waits until summer?"),
                ("prospect", 6.5, 16.0, "We are not starting anything until next quarter."),
                (
                    "rep",
                    16.5,
                    28.0,
                    "We can start a four-week pilot now and let the contract date sit in next quarter. Who should be on the kickoff so the pilot is real?",
                ),
                ("prospect", 28.5, 36.0, "Transportation and the finance clerk."),
                (
                    "rep",
                    36.5,
                    44.0,
                    "I will send a short agenda and we will put the contract date on the kickoff.",
                ),
            ]
        ),
    ),
    CallSpec(
        call_id="hl-012",
        source="srt",
        title="Halcyon Route // Redcedar Mutual — legal and authority",
        started_at="2026-11-19T18:00:00+00:00",
        rep_name="Alex Okonkwo",
        prospect_name="Taylor Nguyen",
        prospect_company="Redcedar Mutual",
        outcome="lost",
        amount=45000,
        diarized=False,
        objection_labels=((0, "security"), (2, "authority")),
        turns=_turns(
            [
                (
                    "prospect",
                    1.0,
                    12.0,
                    "I need to know where the recordings are stored before legal will sign.",
                ),
                (
                    "rep",
                    12.5,
                    78.0,
                    "We also have a dispatch module, a yard module, and a mobile module. I will keep going through the tour so you can see how a driver checks in, how a yard update lands, and how a supervisor reads the board.",
                ),
                (
                    "prospect",
                    78.5,
                    90.0,
                    "I would have to socialize this with our COO before I can say yes.",
                ),
                ("rep", 90.5, 96.0, "I understand."),
                ("prospect", 96.5, 104.0, "Then we should stop here."),
                ("rep", 104.5, 112.0, "I can walk the tour again whenever you want."),
            ]
        ),
    ),
)


def gold_objections() -> list[dict]:
    rows: list[dict] = []
    for call in BOOK:
        for index, category in call.objection_labels:
            turn = call.turns[index]
            if turn.role != "prospect":
                raise ValueError(f"{call.call_id} label {index} is not a buyer turn")
            rows.append(
                {
                    "call_id": call.call_id,
                    "category": category,
                    "verbatim_quote": turn.text,
                    "timestamp_sec": turn.start,
                    "speaker": call.prospect_name,
                }
            )
    return rows


def gold_mentions() -> list[dict]:
    rows: list[dict] = []
    for call in BOOK:
        for turn in call.turns:
            stripped = _FACILITY.sub(" ", turn.text)
            speaker = call.rep_name if turn.role == "rep" else call.prospect_name
            for name in competitor_names(stripped):
                rows.append(
                    {
                        "call_id": call.call_id,
                        "competitor": name,
                        "verbatim_quote": turn.text,
                        "timestamp_sec": turn.start,
                        "speaker": speaker,
                    }
                )
    return rows


DISCLAIMER_TEXT = DISCLAIMER
