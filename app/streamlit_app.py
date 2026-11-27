"""Keel workspace. Reads out/demo/state.json produced by `python -m keel demo`."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "out" / "demo" / "state.json"
PAGES = ["Book", "Calls", "Themes", "Battlecards", "Coaching", "Sync", "Evals"]

st.set_page_config(
    page_title="Keel — call coach",
    page_icon="K",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .stApp { background: #f3efe6; color: #1b2420; }
      header[data-testid="stHeader"] { background: transparent; }
      section[data-testid="stSidebar"] { background: #1b2420; }
      section[data-testid="stSidebar"] * { color: #f3efe6; }
      section[data-testid="stSidebar"] .stRadio label { color: #f3efe6; }
      section[data-testid="stSidebar"] button {
        background: #c24c2c !important;
        color: #fffdf8 !important;
        border: 1px solid #c24c2c !important;
      }
      section[data-testid="stSidebar"] button * { color: #fffdf8 !important; }
      .stMarkdown blockquote {
        color: #1b2420 !important;
        border-left: 3px solid #c24c2c;
        background: #fffdf8;
        padding: 0.2rem 0.8rem;
      }
      .mark {
        display: inline-flex; align-items: center; justify-content: center;
        width: 36px; height: 36px; border-radius: 8px;
        background: #c24c2c; color: #fffdf8; font-weight: 700; letter-spacing: 0;
      }
      .brand { display: flex; gap: 12px; align-items: center; margin-bottom: 8px; }
      .brand h1 { font-family: Georgia, "Iowan Old Style", Palatino, serif; font-size: 32px; margin: 0; letter-spacing: -0.03em; }
      .brand p { margin: 0; color: #5c564c; }
      .banner {
        border: 1px solid #d9cfc0; background: #fffdf8; border-radius: 10px;
        padding: 10px 14px; margin: 8px 0 16px; font-size: 0.92rem;
      }
      .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; }
      .card {
        background: #fffdf8; border: 1px solid #e2d9c8; border-radius: 12px; padding: 12px 14px;
      }
      .card .k { color: #6b645b; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; }
      .card .v { font-family: Georgia, Palatino, serif; font-size: 1.55rem; margin-top: 2px; }
      .card .s { color: #5c564c; font-size: 0.82rem; }
      .good { color: #1e6b52; }
      .bad { color: #8c2f2f; }
      .utt { padding: 8px 0; border-bottom: 1px solid #eadfce; }
      .who { font-size: 0.78rem; color: #6b645b; }
      .hit { background: #f8e6df; border-radius: 8px; padding: 8px 10px; }
      div[data-testid="stCaption"] { color: #5c564c; }
    </style>
    """,
    unsafe_allow_html=True,
)


def pct(value, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.{digits}f}%"


def clock(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


@st.cache_data(show_spinner=False)
def load_state(stamp: float) -> dict:
    del stamp
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def run_pipeline() -> None:
    from keel.config import Settings
    from keel.pipeline import build_state

    with st.spinner("Reading the synthetic book, grounding quotes, publishing cards."):
        build_state(Settings.from_env(ROOT))
    load_state.clear()
    st.rerun()


def metric(label: str, value: str, sub: str) -> str:
    return (
        f'<div class="card"><div class="k">{label}</div>'
        f'<div class="v">{value}</div><div class="s">{sub}</div></div>'
    )


def header() -> None:
    st.markdown(
        """
        <div class="brand">
          <div class="mark">K</div>
          <div>
            <h1>Keel</h1>
            <p>Call coach for Halcyon Route · objections only count if they are quoted</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def banner(text: str) -> None:
    st.markdown(f'<div class="banner">{text}</div>', unsafe_allow_html=True)


with st.sidebar:
    st.markdown("### Keel")
    st.caption("Halcyon Route · synthetic book")
    requested = st.query_params.get("page", "Book")
    if requested not in PAGES:
        requested = "Book"
    page = st.radio("Workspace", PAGES, index=PAGES.index(requested))
    if page != requested:
        st.query_params["page"] = page
    st.divider()
    if st.button("Run pipeline", use_container_width=True):
        run_pipeline()
    st.caption("Offline mock model. No API key. PII is stripped before the prompt is built.")

if not STATE_PATH.exists():
    header()
    banner(
        "No demo output yet. The book is synthetic and stays on this machine until you run the pipeline."
    )
    st.write(
        "Keel has nothing to show until it ingests the twelve Halcyon Route calls, "
        "drops ungrounded quotes, and writes battlecards."
    )
    if st.button("Run the synthetic book"):
        run_pipeline()
    st.stop()

try:
    state = load_state(STATE_PATH.stat().st_mtime)
except json.JSONDecodeError as exc:
    header()
    st.error(f"out/demo/state.json is not valid JSON ({exc}). Run the pipeline again.")
    if st.button("Run the synthetic book"):
        run_pipeline()
    st.stop()

header()
banner(state["disclaimer"])
headline = state["headline"]
evaluation = state["evaluation"]


def page_book() -> None:
    st.markdown(
        "Halcyon Route sells dispatch and yard software. Reps hear the same objections "
        "every week, and the language that won Brightpath is not the language Jordan used "
        "when Bramble asked for a discount. Training leaks because the winning line never "
        "gets back into the wiki. Keel closes that loop: ingest the call, reject any "
        "extraction that is not a verbatim quote with a timestamp, cluster what buyers "
        "actually say, and publish a battlecard whose proof comes only from won deals."
    )
    cards = [
        metric(
            "Closed win rate",
            pct(headline["closed_win_rate"]),
            f"{headline['closed_wins']} won / {headline['closed_losses']} lost",
        ),
        metric(
            "Handling lift", pct(headline["handling_lift"]), "score ≥ 4 versus ≤ 2, closed deals"
        ),
        metric(
            "Objection recall",
            f"{evaluation['objection_recall']:.3f}",
            f"{evaluation['objection_tp']} of {evaluation['objection_tp'] + evaluation['objection_fn']} labeled",
        ),
        metric(
            "Grounding after the gate",
            f"{evaluation['emitted_grounding_rate']:.3f}",
            f"{evaluation['rejected_ungrounded']} ungrounded items rejected",
        ),
        metric(
            "Pricing closed win rate",
            pct(headline["pricing_closed_win_rate"]),
            f"{headline['pricing_wins']} won / {headline['pricing_losses']} lost",
        ),
        metric(
            "Rubric MAE",
            f"{evaluation['rubric_mae']:.3f}",
            f"{evaluation['rubric_n']} calibration lines",
        ),
    ]
    st.markdown(f'<div class="grid">{"".join(cards)}</div>', unsafe_allow_html=True)
    st.markdown("##### The book")
    st.caption(
        f"Provider `{state['llm_provider']}` · {state['embedder_detail']} · "
        f"clusters via {state['clusters']['method']} · Notion {state['notion_mode']}."
    )
    rows = []
    handling = {card["call_id"]: card for card in state["scorecards"]}
    for call in state["calls"]:
        score = handling[call["call_id"]]
        rows.append(
            {
                "Call": call["call_id"],
                "When": call["started_at"][:10],
                "Source": call["source"],
                "Rep": call["rep_name"],
                "Buyer": call["prospect_company"],
                "CRM": call["outcome"],
                "Handling": None
                if score["handling_score"] is None
                else round(score["handling_score"], 1),
                "Next step": "yes" if score["next_step_set"] else "no",
                "Talk ratio": round(score["talk_ratio_rep"], 2),
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.caption(
        "CRM outcome is joined from the export, not guessed by the model. "
        "The mock sets outcome.result to unknown on every call. "
        "Maya’s Quarry call scores 5 and still loses. Call quality is not the whole deal."
    )


def page_calls() -> None:
    calls = state["calls"]
    labels = {f"{call['call_id']} · {call['title']}": call for call in calls}
    wanted = st.query_params.get("call", "hl-005")
    options = list(labels)
    default = next((item for item in options if item.startswith(wanted)), options[0])
    choice = st.selectbox("Call", options, index=options.index(default))
    call = labels[choice]
    st.query_params["call"] = call["call_id"]
    left, right = st.columns([2, 1])
    with right:
        st.markdown(f"**{call['prospect_company']}**")
        st.write(
            f"{call['rep_name']} · {call['outcome']} · {call['source']} · {call['started_at'][:10]}"
        )
        if call["amount"] is not None:
            st.write(f"Amount on the CRM record: ${call['amount']:,.0f}")
        st.caption(f"Prompt sha256 {call['prompt_sha256'][:12]} · PII clear before the model ran.")
        objections = [item for item in state["objections"] if item["call_id"] == call["call_id"]]
        rejected = [item for item in state["rejected"] if item["call_id"] == call["call_id"]]
        st.markdown(f"**{len(objections)} published · {len(rejected)} rejected**")
        for item in rejected:
            st.markdown(f"**Rejected {item['kind']}.** {item['reason']}")
            st.code(item["verbatim_quote"])
    quote_set = {item["verbatim_quote"] for item in objections}
    with left:
        st.markdown("##### Transcript")
        st.caption("This is the redacted text. Highlighted lines were published as objections.")
        for utterance in call["utterances"]:
            css = "utt hit" if utterance["text"] in quote_set else "utt"
            st.markdown(
                f'<div class="{css}"><div class="who">{clock(utterance["start_sec"])} · '
                f"{utterance['speaker_name']} · {utterance['role']}</div>"
                f"{utterance['text']}</div>",
                unsafe_allow_html=True,
            )
        if call["redactions"]:
            st.markdown("##### Redaction, before the model sees the line")
            st.caption(
                "These values are fictional. They are removed so a live model cannot echo them."
            )
            for hit in call["redactions"]:
                st.write(", ".join(hit["kinds"]))
                a, b = st.columns(2)
                a.caption("Original")
                a.code(hit["original"])
                b.caption("Sent to the model")
                b.code(hit["redacted"])


def page_themes() -> None:
    st.markdown(
        "Pricing lines landed in one cluster. "
        "“Until next quarter” landed beside “take a quarter we do not have” because the shared word "
        "is louder than the sales tag. Integration and implementation are single lines, so HDBSCAN "
        "leaves them unclustered. Small book, descriptive counts, not a causal model."
    )
    clusters = state["clusters"]["clusters"]
    if clusters:
        summary = pd.DataFrame(
            [
                {
                    "Theme": cluster["label"],
                    "Lines": cluster["size"],
                    "Closed win rate": pct(cluster["closed_win_rate"]),
                    "Won": cluster["closed_wins"],
                    "Lost": cluster["closed_losses"],
                }
                for cluster in clusters
            ]
        )
        st.dataframe(summary, hide_index=True, use_container_width=True)
    weekly = state["clusters"]["weekly_counts"]
    if weekly:
        frame = pd.DataFrame(weekly).pivot_table(
            index="week", columns="label", values="count", fill_value=0
        )
        st.bar_chart(frame)
        st.caption(f"Cluster method: {state['clusters']['detail']}")
    noise = state["clusters"].get("noise") or []
    if noise:
        st.markdown("##### Unclustered")
        for member in noise:
            st.write(f"{member['call_id']} · {member['category']} · {member['quote']}")
    st.markdown("##### Objection and rebuttal, closed-won rate")
    st.caption(
        "A call can sit in more than one pair. n is the closed deals, not a significance test."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Objection": pair["category"],
                    "Rebuttal": pair["technique"],
                    "Won": pair["wins"],
                    "Lost": pair["losses"],
                    "Closed win rate": pct(pair["closed_win_rate"]),
                }
                for pair in state["pairs"]
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )


def page_cards() -> None:
    cards = state["battlecards"]
    labels = {f"{card['key']} · v{card['version']}": card for card in cards}
    wanted = st.query_params.get("card", "objection:pricing")
    options = list(labels)
    default = next((item for item in options if wanted in item), options[0])
    choice = st.selectbox("Battlecard", options, index=options.index(default))
    card = labels[choice]
    st.query_params["card"] = card["key"]
    st.caption(
        "Proven quotes are copied from calls whose CRM outcome is won. "
        "If a card has no won-call proof, it says so instead of inventing one."
    )
    st.markdown(card["markdown"])
    diff = next((item for item in state["diffs"] if item["key"] == card["key"]), None)
    if diff:
        st.markdown(f"##### Diff from the v{diff['from_version']} baseline")
        st.code(diff["diff"], language="diff")
    else:
        st.caption("No baseline diff for this key. First published version in this run.")


def page_coaching() -> None:
    st.markdown(
        "Talk ratio, questions, monologue length, and whether a next step was set are counted "
        "from the timestamps. Handling is the rubric on the rebuttal that followed each objection. "
        "Alex does not ask a question on these calls. Maya sets a next step on all three, including the one she loses."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Rep": rep["rep_name"],
                    "Calls": rep["calls"],
                    "Closed win rate": pct(rep["closed_win_rate"]),
                    "Talk ratio": round(rep["avg_talk_ratio"], 2),
                    "Questions": round(rep["avg_questions"], 1),
                    "Longest monologue (s)": round(rep["avg_monologue_sec"], 0),
                    "Next step": pct(rep["next_step_rate"], 0),
                    "Handling": None
                    if rep["avg_handling"] is None
                    else round(rep["avg_handling"], 2),
                }
                for rep in state["reps"]
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )
    pick = st.selectbox("Call scorecard", [card["call_id"] for card in state["scorecards"]])
    card = next(item for item in state["scorecards"] if item["call_id"] == pick)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Talk ratio", f"{card['talk_ratio_rep']:.2f}")
    c2.metric("Questions", card["questions_asked"])
    c3.metric("Monologue", f"{card['longest_monologue_sec']:.0f}s")
    c4.metric(
        "Handling", "n/a" if card["handling_score"] is None else f"{card['handling_score']:.1f}"
    )
    st.write(
        "Next step set."
        if card["next_step_set"]
        else "No next step. The detector looks for a concrete send, review, or kickoff."
    )
    if card["next_step_quote"]:
        st.code(card["next_step_quote"])
    if card["objection_scores"]:
        st.dataframe(
            pd.DataFrame(card["objection_scores"]), hide_index=True, use_container_width=True
        )


def page_sync() -> None:
    created = sum(1 for item in state["notion"] if item["action"] == "created")
    updated = sum(1 for item in state["notion"] if item["action"] == "updated")
    unchanged = sum(1 for item in state["notion"] if item["action"] == "unchanged")
    st.markdown(
        f"Notion mode **{state['notion_mode']}**. "
        f"This run: {created} created, {updated} updated, {unchanged} unchanged. "
        "The key is the battlecard id. A second run with the same content hash does not mint a new page."
    )
    keys = [item["external_key"] for item in state["notion"]]
    key = st.selectbox(
        "Notion upsert",
        keys,
        index=keys.index("objection:pricing") if "objection:pricing" in keys else 0,
    )
    row = next(item for item in state["notion"] if item["external_key"] == key)
    st.write(
        f"Action `{row['action']}` · page `{row['notion_page_id']}` · hash `{row['content_hash'][:12]}`"
    )
    st.caption("Body that would be sent to the official Notion API.")
    st.json(row["request"])
    st.markdown("##### Slack weekly digest")
    st.caption(
        f"Mode {state['slack']['mode']} · week ending {state['slack']['week_ending']}. Mock does not post."
    )
    st.code(state["slack"]["payload"].get("text", ""))


def page_evals() -> None:
    gate = "pass" if evaluation["gate_pass"] else "fail"
    st.markdown(f"##### Gate {gate}")
    st.caption(
        "Bars: precision ≥ "
        f"{evaluation['thresholds']['min_precision']:.2f}, recall ≥ "
        f"{evaluation['thresholds']['min_recall']:.2f}, emitted grounding ≥ "
        f"{evaluation['thresholds']['min_grounding']:.2f}, rubric MAE ≤ "
        f"{evaluation['thresholds']['max_rubric_mae']:.2f}."
    )
    cards = [
        metric(
            "Precision",
            f"{evaluation['objection_precision']:.3f}",
            f"tp {evaluation['objection_tp']} · fp {evaluation['objection_fp']}",
        ),
        metric(
            "Recall", f"{evaluation['objection_recall']:.3f}", f"fn {evaluation['objection_fn']}"
        ),
        metric("F1", f"{evaluation['objection_f1']:.3f}", "objections"),
        metric(
            "Mention precision",
            f"{evaluation['mention_precision']:.3f}",
            f"fp {evaluation['mention_fp']}",
        ),
        metric(
            "Pre-gate grounding",
            f"{evaluation['pre_gate_grounding_rate']:.3f}",
            f"{evaluation['grounded_raw_items']}/{evaluation['raw_items']} raw items",
        ),
        metric(
            "Emitted grounding",
            f"{evaluation['emitted_grounding_rate']:.3f}",
            "published quotes only",
        ),
    ]
    st.markdown(f'<div class="grid">{"".join(cards)}</div>', unsafe_allow_html=True)
    if evaluation["false_negatives"]:
        st.markdown("##### Recall miss")
        for item in evaluation["false_negatives"]:
            st.write(f"{item['call_id']} · {item['category']}")
            st.code(item["verbatim_quote"])
            st.caption(item["note"])
    if evaluation["mention_false_positives"]:
        st.markdown("##### Mention false positive")
        for item in evaluation["mention_false_positives"]:
            st.write(item["call_id"])
            st.code(item["verbatim_quote"])
            st.caption(item["note"])
    if evaluation["gate_failures"]:
        st.error("\n".join(evaluation["gate_failures"]))
    else:
        st.success("The labeled fixture gate passed on this run.")


{
    "Book": page_book,
    "Calls": page_calls,
    "Themes": page_themes,
    "Battlecards": page_cards,
    "Coaching": page_coaching,
    "Sync": page_sync,
    "Evals": page_evals,
}[page]()
