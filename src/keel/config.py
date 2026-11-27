"""Runtime settings loaded from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def find_root() -> Path:
    env = os.environ.get("KEEL_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "pyproject.toml").exists():
            return candidate
    return Path.cwd()


def _float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return float(raw)


@dataclass
class Settings:
    llm_provider: str = "mock"
    embedder: str = "auto"
    st_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    cluster_method: str = "auto"
    notion_mode: str = "mock"
    slack_mode: str = "mock"
    notion_token: str = ""
    notion_database_id: str = ""
    notion_version: str = "2022-06-28"
    slack_webhook_url: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-5"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1"
    min_precision: float = 0.85
    min_recall: float = 0.80
    min_grounding: float = 1.0
    max_rubric_mae: float = 0.50
    root: Path = field(default_factory=find_root)
    out_dir: Path | None = None

    @property
    def output_dir(self) -> Path:
        return self.out_dir or (self.root / "out")

    @property
    def synthetic_dir(self) -> Path:
        return self.root / "data" / "synthetic"

    @classmethod
    def from_env(cls, root: Path | None = None) -> Settings:
        root = root or find_root()
        load_dotenv(root / ".env", override=False)
        out = os.environ.get("KEEL_OUT_DIR")
        return cls(
            llm_provider=os.environ.get("KEEL_LLM_PROVIDER", "mock").strip().lower(),
            embedder=os.environ.get("KEEL_EMBEDDER", "auto").strip().lower(),
            st_model=os.environ.get("KEEL_ST_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            cluster_method=os.environ.get("KEEL_CLUSTER_METHOD", "auto").strip().lower(),
            notion_mode=os.environ.get("KEEL_NOTION_MODE", "mock").strip().lower(),
            slack_mode=os.environ.get("KEEL_SLACK_MODE", "mock").strip().lower(),
            notion_token=os.environ.get("NOTION_TOKEN", ""),
            notion_database_id=os.environ.get("NOTION_DATABASE_ID", ""),
            notion_version=os.environ.get("NOTION_VERSION", "2022-06-28"),
            slack_webhook_url=os.environ.get("SLACK_WEBHOOK_URL", ""),
            openai_api_key=os.environ.get("OPENAI_API_KEY", ""),
            openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
            anthropic_model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            ollama_model=os.environ.get("OLLAMA_MODEL", "llama3.1"),
            min_precision=_float("KEEL_EVAL_MIN_PRECISION", 0.85),
            min_recall=_float("KEEL_EVAL_MIN_RECALL", 0.80),
            min_grounding=_float("KEEL_EVAL_MIN_GROUNDING", 1.0),
            max_rubric_mae=_float("KEEL_EVAL_MAX_RUBRIC_MAE", 0.50),
            root=root,
            out_dir=Path(out).resolve() if out else None,
        )
