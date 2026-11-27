"""Pydantic contracts for transcripts, extractions, cards, and the demo state."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Outcome = Literal["won", "lost", "open", "advanced", "stalled"]
Role = Literal["rep", "prospect", "unknown"]
Source = Literal["gong", "chorus", "vtt", "srt"]
ObjectionCategory = Literal[
    "pricing",
    "competitor",
    "timing",
    "authority",
    "security",
    "integration",
    "implementation",
    "trust",
    "other",
]
Technique = Literal[
    "roi_proof",
    "customer_proof",
    "security_proof",
    "timeline_proof",
    "pilot_offer",
    "question",
    "discount",
    "feature_dump",
    "acknowledge_only",
    "generic",
    "none",
]
PricingStance = Literal["too_expensive", "budget_cap", "cheaper_alternative", "discount_ask"]
Sentiment = Literal["positive", "neutral", "negative", "comparison"]


class Utterance(BaseModel):
    speaker_id: str
    speaker_name: str
    role: Role
    start_sec: float
    end_sec: float
    text: str


class Transcript(BaseModel):
    call_id: str
    source: Source
    title: str
    started_at: str
    synthetic: bool = True
    disclaimer: str
    rep_name: str
    prospect_name: str
    prospect_company: str
    outcome: Outcome
    amount: float | None = None
    utterances: list[Utterance]


class LLMObjection(BaseModel):
    category: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    confidence: float = 0.75


class LLMMention(BaseModel):
    competitor: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    sentiment: str = "neutral"


class LLMPricingPushback(BaseModel):
    stance: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str


class LLMRebuttal(BaseModel):
    objection_quote: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    technique: str


class LLMOutcome(BaseModel):
    result: str = "unknown"
    next_step: str | None = None
    evidence_quote: str | None = None
    timestamp_sec: float | None = None


class LLMExtraction(BaseModel):
    """Structured output every provider must return. Quotes are unverified until grounding."""

    objections: list[LLMObjection] = Field(default_factory=list)
    competitor_mentions: list[LLMMention] = Field(default_factory=list)
    pricing_pushback: list[LLMPricingPushback] = Field(default_factory=list)
    rebuttals: list[LLMRebuttal] = Field(default_factory=list)
    outcome: LLMOutcome = Field(default_factory=LLMOutcome)


class RedactionView(BaseModel):
    utterance_index: int
    original: str
    redacted: str
    kinds: list[str]


class CallView(BaseModel):
    call_id: str
    source: str
    title: str
    started_at: str
    rep_name: str
    prospect_name: str
    prospect_company: str
    outcome: str
    amount: float | None
    synthetic: bool
    utterances: list[Utterance]
    redactions: list[RedactionView]
    prompt_sha256: str
    pii_clear: bool
    llm_outcome: str


class PublishedObjection(BaseModel):
    call_id: str
    category: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    confidence: float


class PublishedMention(BaseModel):
    call_id: str
    competitor: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    sentiment: str
    suppressed_reason: str | None = None


class PublishedRebuttal(BaseModel):
    call_id: str
    objection_quote: str
    category: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str
    technique: str
    rubric_score: int
    outcome: str
    latency_sec: float


class PricingPushback(BaseModel):
    call_id: str
    stance: str
    verbatim_quote: str
    timestamp_sec: float
    speaker: str


class RejectedItem(BaseModel):
    call_id: str
    kind: str
    reason: str
    verbatim_quote: str
    timestamp_sec: float | None = None
    speaker: str | None = None


class ClusterMember(BaseModel):
    call_id: str
    quote: str
    category: str
    started_at: str
    outcome: str
    speaker: str


class ClusterInfo(BaseModel):
    cluster_id: int
    label: str
    size: int
    categories: dict[str, int]
    members: list[ClusterMember]
    closed_wins: int
    closed_losses: int
    closed_win_rate: float | None


class WeeklyCount(BaseModel):
    week: str
    label: str
    count: int


class ClusterReport(BaseModel):
    method: str
    embedder: str
    detail: str
    clusters: list[ClusterInfo]
    weekly_counts: list[WeeklyCount]
    noise_count: int
    noise: list[ClusterMember] = []


class Evidence(BaseModel):
    call_id: str
    speaker: str
    prospect_company: str
    timestamp_sec: float
    quote: str
    outcome: str
    technique: str | None = None
    rubric_score: int | None = None


class Battlecard(BaseModel):
    key: str
    kind: Literal["objection", "competitor"]
    title: str
    version: int
    content_hash: str
    markdown: str
    proven: list[Evidence]
    cautionary: list[Evidence]
    mentions: list[Evidence]


class CardDiff(BaseModel):
    key: str
    from_version: int
    to_version: int
    diff: str


class ObjectionScore(BaseModel):
    category: str
    quote: str
    technique: str
    rubric_score: int


class CallScorecard(BaseModel):
    call_id: str
    rep_name: str
    prospect_company: str
    outcome: str
    talk_ratio_rep: float
    rep_seconds: float
    prospect_seconds: float
    questions_asked: int
    longest_monologue_sec: float
    next_step_set: bool
    next_step_quote: str | None
    handling_score: float | None
    objection_scores: list[ObjectionScore]


class RepRollup(BaseModel):
    rep_name: str
    calls: int
    closed_wins: int
    closed_losses: int
    closed_win_rate: float | None
    avg_talk_ratio: float
    avg_questions: float
    avg_monologue_sec: float
    next_step_rate: float
    avg_handling: float | None


class PairStat(BaseModel):
    category: str
    technique: str
    wins: int
    losses: int
    n_closed: int
    closed_win_rate: float | None


class NotionUpsert(BaseModel):
    external_key: str
    action: Literal["created", "updated", "unchanged"]
    notion_page_id: str
    content_hash: str
    request: dict


class SlackDigest(BaseModel):
    mode: str
    week_ending: str
    payload: dict


class GapItem(BaseModel):
    call_id: str
    category: str
    verbatim_quote: str
    speaker: str
    note: str


class EvalReport(BaseModel):
    objection_precision: float
    objection_recall: float
    objection_f1: float
    objection_tp: int
    objection_fp: int
    objection_fn: int
    mention_precision: float
    mention_recall: float
    mention_tp: int
    mention_fp: int
    mention_fn: int
    emitted_grounding_rate: float
    pre_gate_grounding_rate: float
    rejected_ungrounded: int
    raw_items: int
    grounded_raw_items: int
    rubric_mae: float
    rubric_n: int
    gate_pass: bool
    gate_failures: list[str]
    false_negatives: list[GapItem]
    false_positives: list[GapItem]
    mention_false_positives: list[GapItem]
    thresholds: dict[str, float]


class Headline(BaseModel):
    calls: int
    closed_wins: int
    closed_losses: int
    closed_win_rate: float | None
    high_handling_closed_win_rate: float | None
    high_handling_wins: int
    high_handling_losses: int
    low_handling_closed_win_rate: float | None
    low_handling_wins: int
    low_handling_losses: int
    handling_lift: float | None
    objections_published: int
    pricing_closed_win_rate: float | None
    pricing_wins: int
    pricing_losses: int


class DemoState(BaseModel):
    generated_at: str
    synthetic: bool
    disclaimer: str
    seller: str
    llm_provider: str
    embedder: str
    embedder_detail: str
    notion_mode: str
    slack_mode: str
    calls: list[CallView]
    objections: list[PublishedObjection]
    mentions: list[PublishedMention]
    rebuttals: list[PublishedRebuttal]
    pricing_pushback: list[PricingPushback]
    rejected: list[RejectedItem]
    clusters: ClusterReport
    battlecards: list[Battlecard]
    diffs: list[CardDiff]
    scorecards: list[CallScorecard]
    reps: list[RepRollup]
    pairs: list[PairStat]
    notion: list[NotionUpsert]
    slack: SlackDigest
    evaluation: EvalReport
    headline: Headline
