"""Structured paths over read-only, query-local event layers."""
from dataclasses import dataclass
from collections import defaultdict
from heapq import nsmallest
from time import perf_counter
import json
import re
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Event:
    mode: str
    text: str


@dataclass(frozen=True)
class Link:
    op: str
    bound_ms: int | None


@dataclass(frozen=True)
class Chain:
    events: tuple[Event, ...]
    links: tuple[Link, ...]


def parse(source):
    if len(source) > 4000:
        raise ValueError("Query exceeds 4000 characters.")
    pos = 0
    def take(pattern):
        nonlocal pos
        match = re.compile(r"\s*(?:" + pattern + ")", re.I).match(source, pos)
        if match:
            pos = match.end()
        return match

    branches = []
    while True:
        events, links = [], []
        while True:
            mode = take(r"(all|visual|speech|phrase|sound|ocr)\s*:")
            if not mode:
                raise ValueError(f"Expected modality and colon at character {pos+1}.")
            take(r"\s*")
            if source[pos:pos+1] != '"':
                raise ValueError(f"Expected double-quoted event at character {pos+1}.")
            try:
                value, size = json.JSONDecoder().raw_decode(source[pos:])
            except ValueError as exc:
                raise ValueError(f"Expected double-quoted event at character {pos+1}.") from exc
            if not isinstance(value,str) or not 1 <= len(value.strip()) <= 500:
                raise ValueError("Event text must contain 1–500 characters.")
            pos += size
            events.append(Event(mode[1].lower(),value.strip()))
            if len(events)>8:
                raise ValueError("Maximum eight events per sequence.")
            operator = take(r"(BEFORE|AFTER|OVERLAPS|AND)\b")
            bound = None
            if take(r"WITHIN\b"):
                number = take(r"([0-9]{1,4}(?:\.[0-9]{1,3})?)\s+SECONDS\b")
                if not number:
                    raise ValueError("Expected WITHIN 0–9999.999 SECONDS.")
                bound = round(float(number[1])*1000)
            if not operator and bound is None:
                break
            links.append(Link(operator[1].upper() if operator else "AND",bound))
        if len(events)<2:
            raise ValueError("Each OR alternative must contain at least two events.")
        branches.append(Chain(tuple(events),tuple(links)))
        if not source[pos:].strip():
            return tuple(branches)
        if not take(r"OR\b") or len(branches)>=4:
            raise ValueError(f"Expected end or OR at character {pos+1} (maximum four alternatives).")


def edge(a,b,link):
    if a["video_id"] != b["video_id"]:
        return None
    x,y = a["timestamp_ms"], b["timestamp_ms"]
    xe = a["end_ms"] if a["end_ms"] is not None else x
    ye = b["end_ms"] if b["end_ms"] is not None else y
    if (x,xe,a["modality"]) == (y,ye,b["modality"]):
        return None
    before = xe <= y and x < y
    after = ye <= x and y < x
    if (link.op=="BEFORE" and not before or link.op=="AFTER" and not after
            or link.op=="OVERLAPS" and (before or after)):
        return None
    gap = max(0,y-xe,x-ye)
    return gap if link.bound_ms is None or gap <= link.bound_ms else None


def occurrence_ids(hits):
    """Group uninterrupted point evidence, allowing a single missed frame sample."""
    from .media import INTERVAL_MS
    ids = {}
    previous = {}
    for hit in sorted(hits, key=lambda h: h["timestamp_ms"]):
        video, stamp = hit["video_id"], hit["timestamp_ms"]
        last, first = previous.get(video, (None, stamp))
        # Bin by sampling slot so variable frame-rate jitter does not split a run.
        slot = stamp // INTERVAL_MS
        if last is None or slot - last > 2:
            first = stamp
        ids[video, stamp] = first
        previous[video] = slot, first
    return ids


def solve(layers, links, k, penalty, repeated=None):
    # A prefix is (-additive score, tuple of layer-local indices), sorted best first.
    prefixes = [[(-1/rank,(rank-1,))] for rank in range(1,len(layers[0])+1)]
    edges = 0
    for i, link in enumerate(links,1):
        by_video = defaultdict(list)
        for j, a in enumerate(layers[i-1]):
            by_video[a["video_id"]].append((j,a))
        following = []
        for j,b in enumerate(layers[i]):
            choices = []
            for prev,a in by_video[b["video_id"]]:
                if repeated and i in repeated:
                    runs = repeated[i]
                    if runs[a["video_id"],a["timestamp_ms"]] == runs[b["video_id"],b["timestamp_ms"]]:
                        continue
                gap = edge(a,b,link)
                if gap is None:
                    continue
                edges += 1
                cost = penalty*gap/1000 - 1/(j+1)
                choices.extend((score+cost,path+(j,)) for score,path in prefixes[prev])
            following.append(nsmallest(k,choices))
        prefixes = following
    return nsmallest(k,(p for paths in prefixes for p in paths)), edges


@lru_cache(maxsize=1)
def thresholds():
    return json.loads((Path(__file__).resolve().parents[1]/"evaluation"/"sequence-thresholds.json").read_text())


def event_hits(encoder,event,depth):
    from .retrieval import search
    from .fusion import MODES, fuse
    exact = event.mode == "phrase"
    modes = MODES if event.mode=="all" else ("speech" if exact else event.mode,)
    lists = {}
    for mode in modes:
        hits = search(encoder,event.text,max(50,depth*3) if event.mode=="all" else depth,mode,
                      exact=exact, whole_phrase=exact)
        if mode!="ocr" and not exact:
            floor = thresholds()[mode]
            phrase = re.compile(r"(?<!\w)" + re.escape(event.text) + r"(?!\w)", re.I)
            hits = [h for h in hits if h["score"] >= floor or
                    (mode == "speech" and phrase.search(h["evidence"] or ""))]
        lists[mode] = hits
    return fuse(lists)[:depth] if event.mode=="all" else lists[modes[0]]


def sequence_search(encoder, source, limit, depth, penalty):
    branches = parse(source)
    started = perf_counter()
    pools = {}
    for branch in branches:
        for event in branch.events:
            if event not in pools:
                pools[event] = event_hits(encoder,event,depth)
    retrieved = perf_counter()
    matches, diagnostics = [], []
    for branch in dict.fromkeys(branches):
        alternative = branches.index(branch)
        layers = [pools[e] for e in branch.events]
        repeated = {}
        for i in range(1, len(branch.events)):
            left, right = branch.events[i-1:i+1]
            if left.mode == right.mode and left.mode in ("visual", "ocr") and left.text.casefold() == right.text.casefold():
                repeated[i] = occurrence_ids(layers[i-1] + layers[i])
        paths,edges = solve(layers,branch.links,limit,penalty,repeated)
        counts = list(map(len,layers))
        diagnostics.append(dict(counts=counts,edges=edges,status="matched" if paths else
                                "empty_layer" if not all(counts) else "no_valid_path"))
        for cost,indices in paths:
            events = [dict(**layers[i][j],query=branch.events[i].text, source_rank=j+1)
                      for i,j in enumerate(indices)]
            matches.append(dict(score=-cost/len(indices),alternative=alternative,events=events))
    matches.sort(key=lambda row:-row["score"])
    return dict(matches=matches[:limit], branches=diagnostics,
                retrieval_ms=round((retrieved-started)*1000,2),
                graph_ms=round((perf_counter()-retrieved)*1000,2))
