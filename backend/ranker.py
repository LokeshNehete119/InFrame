"""Optional linear reranker. Its JSON artifact contains only numbers and provenance."""
import json
import math
from pathlib import Path

from .fusion import MODES, RRF_K

FEATURES = [f"{m}_{f}" for m in MODES for f in ("reciprocal_rank", "cosine")] + ["modalities", "aligned_pairs"]


def features(moment):
    best = {}
    for item in moment["items"]:
        m = item["modality"]
        if m not in best or item["rank"] < best[m]["rank"]:
            best[m] = item
    row = []
    for mode in MODES:
        item = best.get(mode)
        row.extend([1 / item["rank"], item["score"] or 0.] if item else [0., 0.])
    aligned = 0
    items = list(best.values())
    for i, a in enumerate(items):
        for b in items[:i]:
            # A point occupies one millisecond solely for this intersection test.
            if max(a["timestamp_ms"], b["timestamp_ms"]) < min(
                    a["end_ms"] or a["timestamp_ms"]+1, b["end_ms"] or b["timestamp_ms"]+1):
                aligned += 1
    return row + [len(best), aligned]


class Ranker:
    def __init__(self, artifact):
        if artifact["features"] != FEATURES or artifact["rrf_k"] != RRF_K:
            raise ValueError("Ranker feature schema mismatch.")
        self.coef = artifact["coefficients"]
        if len(self.coef) != len(FEATURES) or not all(math.isfinite(c) for c in self.coef):
            raise ValueError("Invalid ranker coefficients.")
        self.train_groups = set(artifact["train_groups"])
        self.train_videos = set(artifact["train_videos"])

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf8")))

    def sort(self, hits):
        # The intercept is constant across candidates and cannot affect ordering.
        scored = [{**hit, "rerank_score": sum(c*x for c,x in zip(self.coef, features(hit)))}
                  for hit in hits]
        return sorted(scored, key=lambda h: -h["rerank_score"])
