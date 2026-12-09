"""Offline label collection, held-out evaluation and optional supervised reranking."""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from typing import Literal

from filelock import FileLock
from pydantic import BaseModel, Field, model_validator

from .db import connect
from .encoder import Encoder
from .fusion import MODES, RRF_K, fuse, weights_for
from .ranker import FEATURES, Ranker, features
from .retrieval import candidates, search


class Video(BaseModel):
    group: str = Field(min_length=1)
    split: Literal["train","test"]


class Target(BaseModel):
    video: str
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def valid_time(self):
        if self.end_ms < self.start_ms:
            raise ValueError("Target ends before it starts.")
        return self


class Judgment(BaseModel):
    query: str = Field(min_length=1)
    split: Literal["train","test"]
    provenance: Literal["human","reference","source_review"]
    reviewer: str = Field(min_length=1)
    reviewed_video: str | None = None
    targets: list[Target]


class Dataset(BaseModel):
    videos: dict[str,Video]
    judgments: list[Judgment]

    @model_validator(mode="after")
    def check_split(self):
        groups = {}
        for video in self.videos.values():
            if groups.setdefault(video.group, video.split) != video.split:
                raise ValueError("A source footage group crosses splits.")
        seen = set()
        for j in self.judgments:
            identity = (j.query.strip().casefold(), j.split)
            if identity in seen or not identity[0]:
                raise ValueError("Duplicate or blank query in split.")
            seen.add(identity)
            if j.provenance == "source_review" and not j.reviewed_video:
                raise ValueError("A published judgment needs its reviewed video.")
            if j.reviewed_video and (j.reviewed_video not in self.videos or self.videos[j.reviewed_video].split != j.split):
                raise ValueError("Reviewed video is outside the selected split.")
            for t in j.targets:
                if j.reviewed_video and t.video != j.reviewed_video:
                    raise ValueError("Target is outside the reviewed video.")
                if t.video not in self.videos or self.videos[t.video].split != j.split:
                    raise ValueError("Judgment refers to a video outside its split.")
        return self


def matches(hit, target):
    if hit["name"] != target.video:
        return False
    start, end = hit["timestamp_ms"], hit["end_ms"]
    lo, hi = target.start_ms, target.end_ms
    if end is None or lo == hi:
        return lo-1000 <= start <= hi+1000
    overlap = max(0, min(end,hi)-max(start,lo))
    return overlap / max(1,max(end,hi)-min(start,lo)) >= 0.3


def metrics(hits, targets, k):
    if not targets:
        return {"false_return":int(bool(hits[:k]))}
    found = set()
    reciprocal = 0.
    for rank, hit in enumerate(hits[:k], 1):
        eligible = [i for i,t in enumerate(targets) if i not in found and matches(hit,t)]
        if eligible:
            found.add(min(eligible, key=lambda i: abs(targets[i].start_ms-hit["timestamp_ms"])))
            if not reciprocal:
                reciprocal = 1/rank
    localized = bool(hits) and any(matches(hits[0], t) and abs(hits[0]["timestamp_ms"]-t.start_ms)<=2000
                                   for t in targets)
    return {"recall":len(found)/len(targets), "mrr":reciprocal, "localized":int(localized)}


def scope(data, split):
    names = [n for n,v in data.videos.items() if v.split == split]
    with connect() as conn:
        rows = conn.execute("SELECT id,name,duration FROM videos WHERE name=ANY(%s::text[])", (names,)).fetchall()
    if sorted(r["name"] for r in rows) != sorted(names):
        raise ValueError("Each labeled filename must identify exactly one indexed video.")
    durations = {r["name"]:round(1000*r["duration"]) for r in rows}
    validate_durations(data, split, durations)
    return [r["id"] for r in rows]


def validate_durations(data, split, durations):
    for judgment in data.judgments:
        if judgment.split == split:
            for target in judgment.targets:
                if target.end_ms > durations[target.video]:
                    raise ValueError(f"Target at {target.end_ms} ms extends beyond {target.video}.")


def evaluate(data, encoder, k=5, ranker=None):
    ids = scope(data,"test")
    test_groups = {v.group for v in data.videos.values() if v.split=="test"}
    test_names = {n for n,v in data.videos.items() if v.split=="test"}
    if ranker and (test_groups & ranker.train_groups or test_names & ranker.train_videos):
        raise ValueError("Training footage appears in the test corpus.")
    detail = []
    for label in data.judgments:
        if label.split != "test":
            continue
        lists = candidates(encoder, label.query, max(50,k*3), weights_for(), ids)
        lists["rrf"] = fuse(lists)
        if ranker:
            lists["learned"] = ranker.sort(lists["rrf"])
        detail.append({"query":label.query,"systems":{name:metrics(hits,label.targets,k) for name,hits in lists.items()}})
    if not detail:
        raise ValueError("Add held-out judgments before evaluation.")
    aggregate = {}
    for system in detail[0]["systems"]:
        rows = [d["systems"][system] for d in detail]
        aggregate[system] = {m:mean(row[m] for row in rows if m in row) for m in set().union(*rows)}
    return {"k":k,"systems":aggregate,"queries":detail}


def train(data, encoder):
    labels = [j for j in data.judgments if j.split=="train" and j.provenance in ("human","source_review")]
    videos = {n for n,v in data.videos.items() if v.split=="train"}
    groups = {data.videos[t.video].group for j in labels for t in j.targets}
    if len(labels)<20 or len(groups)<3:
        raise ValueError("Training requires 20 human-reviewed train queries and positives across 3 source groups.")
    if not any(j.split=="test" for j in data.judgments):
        raise ValueError("Reserve a judged video-disjoint test corpus first.")
    ids = scope(data,"train")
    x, y = [], []
    # An offline batch can amortize model switches while keeping one model resident.
    pools = [{} for _ in labels]
    for mode in MODES:
        for judgment, pool in zip(labels, pools):
            pool[mode] = search(encoder, judgment.query, 50, mode, video_ids=ids)
    for j, pool in zip(labels, pools):
        for hit in fuse(pool):
            if j.reviewed_video and hit["name"] != j.reviewed_video:
                continue
            x.append(features(hit))
            y.append(int(any(matches(hit,t) for t in j.targets)))
    if min(sum(y),len(y)-sum(y)) < 20:
        raise ValueError("Training needs at least 20 positive and 20 negative candidate moments.")
    from sklearn.linear_model import LogisticRegression
    from sklearn import __version__ as sklearn_version
    model = LogisticRegression(class_weight="balanced",max_iter=500,random_state=0).fit(x,y)
    label_bytes = json.dumps([j.model_dump() for j in labels],sort_keys=True).encode("utf8")
    return {"features":FEATURES,"rrf_k":RRF_K,"coefficients":model.coef_[0].tolist(),
            "estimator":"sklearn.linear_model.LogisticRegression","sklearn_version":sklearn_version,
            "training_labels_sha256":sha256(label_bytes).hexdigest(),
            "training_counts":{"queries":len(labels),"positive":sum(y),"negative":len(y)-sum(y),
                               "positive_source_groups":len(groups)},
            "train_groups":sorted({data.videos[n].group for n in videos}),"train_videos":sorted(videos)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["label","evaluate","train"])
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--ranker", type=Path)
    parser.add_argument("--media", type=Path, help="Index corpus files from this directory in a disposable schema")
    parser.add_argument("--k", type=int, choices=range(1,51), default=5)
    args = parser.parse_args()
    data = Dataset.model_validate_json(args.dataset.read_text(encoding="utf8"))
    if args.action=="label":
        split = input("Reviewed split (train/test): ").strip()
        print("Review every listed video for this query:", [n for n,v in data.videos.items() if v.split==split])
        query = input("Query: ").strip()
        reviewer = input("Reviewer: ").strip()
        targets = json.loads(input('Relevant intervals as JSON [{"video":"filename","start_ms":0,"end_ms":1000}], or []: '))
        if input("Have you reviewed the entire split for this query? [yes/no] ").strip()!="yes":
            return
        judgment = Judgment(query=query, reviewer=reviewer, provenance="human", split=split, targets=targets)
        with FileLock(str(args.dataset) + ".lock", timeout=10):
            latest = Dataset.model_validate_json(args.dataset.read_text(encoding="utf8"))
            if latest.videos != data.videos:
                raise ValueError("The corpus changed during review. Review the new split before saving.")
            latest.judgments.append(judgment)
            Dataset.model_validate(latest.model_dump())
            pending = args.dataset.with_suffix(args.dataset.suffix + ".pending")
            pending.write_text(latest.model_dump_json(indent=2), encoding="utf8")
            pending.replace(args.dataset)
    else:
        from .evaluate import indexed
        split = "train" if args.action=="train" else "test"
        paths = [args.media/n for n,v in data.videos.items() if v.split==split] if args.media else []
        if paths:
            from .media import inspect_video
            validate_durations(data, split, {p.name:round(1000*inspect_video(p)) for p in paths})
        with indexed(paths, filenames=True, report=False) if args.media else nullcontext():
            if args.action=="train":
                if not args.ranker:
                    parser.error("Choose an output path with --ranker.")
                artifact = train(data,Encoder())
                with args.ranker.open("x",encoding="utf8") as out:
                    json.dump(artifact,out,indent=2)
            else:
                ranker = Ranker.load(args.ranker) if args.ranker else None
                print(json.dumps(evaluate(data,Encoder(),args.k,ranker),indent=2))


if __name__=="__main__":
    main()
