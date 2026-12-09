"""Fuse ranked evidence on a video's original playback timeline."""
from collections import defaultdict
from math import isfinite

MODES = ("visual", "speech", "sound", "ocr")
RRF_K = 60
FRAME_GAP_MS = 2200


def weights_for(overrides=None):
    weights = dict.fromkeys(MODES, 1.0)
    weights.update(overrides or {})
    if set(weights) != set(MODES) or not all(isfinite(w) and 0 <= w <= 100 for w in weights.values()):
        raise ValueError("Weights must be finite values from 0 to 100 for known modalities.")
    if not any(weights.values()):
        raise ValueError("Enable at least one modality.")
    return weights


def affinity(anchor, item):
    """Higher is better. None means these times cannot describe the same moment."""
    a, b = anchor["timestamp_ms"], item["timestamp_ms"]
    ae, be = anchor["end_ms"], item["end_ms"]
    if ae is None and be is None:
        gap = abs(a-b)
        return -gap if gap <= FRAME_GAP_MS else None
    if ae is None:
        return -abs(a-(b+be)/2) if b <= a < be else None
    if be is None:
        return -abs(b-(a+ae)/2) if a <= b < ae else None
    overlap = min(ae, be) - max(a, b)
    return overlap / (max(ae, be)-min(a, b)) if overlap > 0 else None


def fuse(lists, overrides=None):
    weights = weights_for(overrides)
    videos = defaultdict(list)
    for mode, hits in lists.items():
        if weights[mode]:
            for rank, hit in enumerate(hits, 1):
                videos[hit["video_id"]].append(dict(hit, rank=rank, vote=weights[mode]/(RRF_K+rank)))

    moments = []
    for hits in videos.values():
        # Fixed anchors prevent a chain of two-second neighbours spanning a whole video.
        # Place points first so a long audio window cannot absorb a series of scenes.
        hits.sort(key=lambda h: (h["end_ms"] is not None, -h["vote"], h["timestamp_ms"], h["modality"]))
        clusters = []
        for hit in hits:
            choices = [(value, i) for i, group in enumerate(clusters)
                       if (value := affinity(group[0], hit)) is not None]
            if choices:
                _, closest = max(choices, key=lambda choice: choice[0])
                clusters[closest].append(hit)
            else:
                clusters.append([hit])

        for group in clusters:
            anchor = group[0]
            ordered = sorted(group, key=lambda h: (-h["vote"], h["modality"], h["rank"]))
            votes = {}
            for item in ordered:
                item["contributes"] = item["modality"] not in votes
                votes.setdefault(item["modality"], item["vote"])
            moments.append({**anchor, "modality":"all", "score":None, "evidence":None,
                            "rrf_score":sum(votes.values()), "contributions":votes,
                            "items":ordered})
    return sorted(moments, key=lambda h: (-h["rrf_score"], str(h["video_id"]), h["timestamp_ms"]))
