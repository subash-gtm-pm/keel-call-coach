"""Objection clustering.

Default resolution order for `KEEL_EMBEDDER=auto`:
1. local sentence-transformers model, when the package and weights import
2. TF-IDF with a sales lexicon, which stays offline and deterministic
"""

from __future__ import annotations

from collections import Counter

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from keel.lexicon import lexicon_document
from keel.models import (
    ClusterInfo,
    ClusterMember,
    ClusterReport,
    PublishedObjection,
    Transcript,
    WeeklyCount,
)


class EmbedderError(RuntimeError):
    pass


def sentence_transformer_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        return False
    return True


def load_sentence_transformer(model_name: str):
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise EmbedderError(
            "sentence-transformers is not installed. "
            "Install with `pip install 'keel[embeddings]'` or set KEEL_EMBEDDER=tfidf."
        ) from exc
    return SentenceTransformer(model_name)


class SentenceTransformerEmbedder:
    name = "sentence-transformers"

    def __init__(self, model_name: str, encoder=None) -> None:
        self.model_name = model_name
        if encoder is None:
            model = load_sentence_transformer(model_name)
            self._encode = lambda texts: np.asarray(
                model.encode(texts, normalize_embeddings=True), dtype=float
            )
        else:
            self._encode = encoder

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0))
        return np.asarray(self._encode(texts), dtype=float)


class TfidfEmbedder:
    name = "tfidf"

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0))
        weighted = [lexicon_document(text) for text in texts]
        matrix = TfidfVectorizer(ngram_range=(1, 2), min_df=1).fit_transform(weighted)
        return normalize(matrix).toarray()


def build_embedder(
    choice: str, model_name: str
) -> tuple[SentenceTransformerEmbedder | TfidfEmbedder, str]:
    choice = choice.lower()
    if choice == "tfidf":
        return TfidfEmbedder(), "tfidf · sales-lexicon weighted TF–IDF"
    if choice == "sentence-transformers":
        embedder = SentenceTransformerEmbedder(model_name)
        return embedder, f"sentence-transformers · {model_name}"
    if choice == "auto":
        if sentence_transformer_available():
            try:
                embedder = SentenceTransformerEmbedder(model_name)
                return embedder, f"sentence-transformers · {model_name}"
            except Exception:
                pass
        return (
            TfidfEmbedder(),
            "tfidf · sales-lexicon weighted TF–IDF (sentence-transformers unavailable)",
        )
    raise EmbedderError(
        f"Unknown KEEL_EMBEDDER={choice!r}. Use auto, sentence-transformers, or tfidf."
    )


def _labels(matrix: np.ndarray, method: str) -> tuple[np.ndarray, str, str]:
    count = len(matrix)
    if count == 0:
        return np.array([], dtype=int), "none", "no objections"
    if count == 1:
        return np.array([0], dtype=int), "singleton", "one objection"
    failure = "skipped"
    if method in {"auto", "hdbscan"} and count >= 4:
        try:
            from sklearn.cluster import HDBSCAN

            model = HDBSCAN(min_cluster_size=2, min_samples=1, metric="euclidean", copy=True)
            labels = np.asarray(model.fit_predict(matrix), dtype=int)
            n_clusters = len(set(labels.tolist()) - {-1})
            if n_clusters >= 2:
                return labels, "hdbscan", f"{n_clusters} dense clusters"
            failure = "HDBSCAN returned fewer than 2 clusters"
            if method == "hdbscan":
                return labels, "hdbscan", failure
        except Exception as exc:  # pragma: no cover - depends on sklearn build
            failure = str(exc)
            if method == "hdbscan":
                raise
    k = min(6, max(2, count // 3))
    labels = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(matrix)
    return np.asarray(labels, dtype=int), "kmeans", f"k={k}; {failure}"


def _week(started_at: str) -> str:
    # started_at is ISO-8601. Avoid a datetime import cycle and stay deterministic.
    from datetime import datetime

    stamp = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
    year, week, _day = stamp.isocalendar()
    return f"{year}-W{week:02d}"


def _rate(wins: int, losses: int) -> float | None:
    closed = wins + losses
    if closed == 0:
        return None
    return wins / closed


def cluster_objections(
    objections: list[PublishedObjection],
    transcripts: list[Transcript],
    embedder,
    embedder_detail: str,
    method: str = "auto",
) -> ClusterReport:
    by_id = {item.call_id: item for item in transcripts}
    if not objections:
        return ClusterReport(
            method="none",
            embedder=embedder.name,
            detail="no objections",
            clusters=[],
            weekly_counts=[],
            noise_count=0,
            noise=[],
        )
    matrix = embedder.embed([item.verbatim_quote for item in objections])
    labels, used, detail = _labels(matrix, method)
    grouped: dict[int, list[ClusterMember]] = {}
    for objection, label in zip(objections, labels.tolist(), strict=True):
        call = by_id[objection.call_id]
        grouped.setdefault(int(label), []).append(
            ClusterMember(
                call_id=objection.call_id,
                quote=objection.verbatim_quote,
                category=objection.category,
                started_at=call.started_at,
                outcome=call.outcome,
                speaker=objection.speaker,
            )
        )
    noise = grouped.pop(-1, [])
    drafted: list[tuple[int, list[ClusterMember]]] = sorted(
        grouped.items(), key=lambda item: (-len(item[1]), item[0])
    )
    seen: Counter[str] = Counter()
    clusters: list[ClusterInfo] = []
    for cluster_id, members in drafted:
        categories = Counter(member.category for member in members)
        base = categories.most_common(1)[0][0]
        seen[base] += 1
        label = base if seen[base] == 1 else f"{base} ({seen[base]})"
        call_ids = {member.call_id for member in members}
        wins = sum(1 for call_id in call_ids if by_id[call_id].outcome == "won")
        losses = sum(1 for call_id in call_ids if by_id[call_id].outcome == "lost")
        clusters.append(
            ClusterInfo(
                cluster_id=cluster_id,
                label=label,
                size=len(members),
                categories=dict(categories),
                members=members,
                closed_wins=wins,
                closed_losses=losses,
                closed_win_rate=_rate(wins, losses),
            )
        )
    weekly: Counter[tuple[str, str]] = Counter()
    label_by_quote = {}
    for cluster in clusters:
        for member in cluster.members:
            label_by_quote[(member.call_id, member.quote)] = cluster.label
    for member in noise:
        label_by_quote[(member.call_id, member.quote)] = "unclustered"
    for objection in objections:
        label = label_by_quote.get((objection.call_id, objection.verbatim_quote), "unclustered")
        weekly[(_week(by_id[objection.call_id].started_at), label)] += 1
    weekly_counts = [
        WeeklyCount(week=week, label=label, count=count)
        for (week, label), count in sorted(weekly.items())
    ]
    return ClusterReport(
        method=used,
        embedder=embedder.name,
        detail=f"{embedder_detail}. {detail}",
        clusters=clusters,
        weekly_counts=weekly_counts,
        noise_count=len(noise),
        noise=noise,
    )
