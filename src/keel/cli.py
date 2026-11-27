"""Command line."""

from __future__ import annotations

import argparse

from keel.config import Settings
from keel.pipeline import build_state, render_summary
from keel.synthetic.export import export_corpus


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="keel",
        description="Ground objections from sales calls and publish battlecards.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="Run the synthetic book end to end and write out/demo")
    eval_parser = sub.add_parser(
        "eval", help="Score the labeled fixtures and optionally enforce the CI gate"
    )
    eval_parser.add_argument(
        "--gate",
        action="store_true",
        help="Exit 1 when precision, recall, grounding, or rubric MAE miss the configured bar",
    )
    sub.add_parser(
        "export", help="Write Gong, Chorus VTT, and SRT fixtures from the synthetic book"
    )
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "export":
        export_corpus(settings.synthetic_dir, settings.root / "data" / "evals" / "gold.json")
        print(f"Wrote fixtures under {settings.synthetic_dir}")
        return 0
    state = build_state(settings)
    print(render_summary(state), end="")
    print(f"Wrote {settings.output_dir / 'demo' / 'state.json'}")
    if args.command == "eval" and args.gate and not state.evaluation.gate_pass:
        return 1
    return 0
