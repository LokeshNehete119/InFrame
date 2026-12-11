"""Source-disjoint offline benchmark. Run after evaluation.phase6_prepare."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import mean
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from fastapi.testclient import TestClient

from backend import api, temporal
from backend.evaluate import indexed
from backend.fusion import fuse, weights_for
from backend.ranker import Ranker
from backend.ranking_eval import Target, matches, metrics
from backend.retrieval import candidates, search
from evaluation.genai import verify_citations
from evaluation.phase6_labels import CAL, CAL_QA, COMPILE, QA, SEQUENCES, TEST
from evaluation.phase6_prepare import SPLITS

BASE = Path(__file__).parent
# Freeze the pre-6A baseline even if application defaults change later.
BASELINE = 0.8182395696640015


def validate(ranker):
    seen = {}
    for split, files in SPLITS.items():
        for src, _, audio in files.values():
            for parent in (src, audio):
                if parent in (None, "silent"):
                    continue
                training_group = "charades-" + Path(parent).stem.lower()
                if (seen.setdefault(parent, split) != split or parent in ranker.train_videos
                        or training_group in ranker.train_groups):
                    raise ValueError(f"Source crosses splits or training: {parent}")
    for split, rows in (("calibration", CAL), ("heldout", TEST)):
        for _, _, name, spans in rows:
            assert bool(name) == bool(spans)
            assert not name or name in SPLITS[split]
            assert all(0 <= lo < hi for lo, hi in spans)


def targets(name, spans):
    return [Target(video=name,start_ms=lo,end_ms=hi) for lo,hi in spans]


def scored_counts(rows):
    tp = sum(r["correct"] for r in rows)
    fp = sum(r["returned"] and not r["correct"] for r in rows)
    fn = sum(r["positive"] and not r["correct"] for r in rows)
    negatives = [r for r in rows if not r["positive"]]
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                absent_fpr=mean(r["returned"] for r in negatives) if negatives else None)


def speech_pool(labels):
    return [(q,targets(name, spans),search(api.encoder,q,25,"speech"))
            for mode,q,name,spans in labels if mode=="speech"]


def filter_report(pool, floor):
    rows = []
    for q, gold, hits in pool:
        phrase = re.compile(r"(?<!\w)"+re.escape(q)+r"(?!\w)",re.I)
        hit = next((h for h in hits if h["score"]>=floor or phrase.search(h["evidence"])),None)
        rows.append(dict(query=q,positive=bool(gold),returned=bool(hit),
                         hit=brief(hit) if hit else None,
                         correct=bool(hit and any(matches(hit,t) for t in gold))))
    return dict(counts=scored_counts(rows), rows=rows)


def brief(hit):
    return {k:hit[k] for k in ("name","timestamp_ms","end_ms","score","modality")}


def calibrate():
    pool = speech_pool(CAL)
    cuts = {BASELINE} | {h["score"] for _,_,hits in pool for h in hits}
    def objective(cut):
        c = filter_report(pool,cut)["counts"]
        denom = 1.25*c["tp"]+c["fp"]+.25*c["fn"]
        return (1.25*c["tp"]/denom if denom else 0, cut==BASELINE, cut)
    winner = max(cuts,key=objective)
    return dict(floor=winner,baseline=filter_report(pool,BASELINE),selected=filter_report(pool,winner))


def rankings(ranker):
    rows = []
    weights = weights_for(None)
    for mode,q,name,spans in TEST:
        lists = candidates(api.encoder,q,50,weights)
        fused = fuse(lists,weights)
        gold = targets(name,spans)
        for method,hits in ((mode,lists[mode]),("rrf",fused),("learned",ranker.sort(fused))):
            rows.append(dict(method=method,query=q,hits=list(map(brief,hits[:5])),
                             metrics=metrics(hits,gold,5),recall1=metrics(hits,gold,1).get("recall")))
    summary = {}
    for method in sorted({r["method"] for r in rows}):
        group = [r for r in rows if r["method"]==method]
        pos = [r for r in group if r["recall1"] is not None]
        neg = [r for r in group if r["recall1"] is None]
        summary[method] = dict(positives=len(pos), absent=len(neg), recall1=mean(r["recall1"] for r in pos),
                               absent_fpr=mean(r["metrics"]["false_return"] for r in neg),
                               **{k:mean(r["metrics"][k] for r in pos) for k in ("recall","mrr","localized")})
    # Both interpretations are acceptable for this separately reported probe.
    query = "the welcome"
    gold = targets("lesson.mp4", [(21000,28300),(35000,43000)])
    fused = fuse(candidates(api.encoder,query,50,weights),weights)
    ambiguous = {method: dict(hits=list(map(brief,hits[:5])), metrics=metrics(hits,gold,5))
                 for method,hits in (("rrf",fused),("learned",ranker.sort(fused)))}
    return dict(summary=summary,rows=rows,ambiguity=dict(query=query,results=ambiguous))


def sequences(floor):
    rows = []
    settings = {**temporal.thresholds(),"speech":floor}
    with patch.object(temporal,"thresholds",return_value=settings):
        for query,name,spans in SEQUENCES:
            result = temporal.sequence_search(api.encoder,query,1,25,.01)
            events = result["matches"][0]["events"] if result["matches"] else []
            correct = bool(name and len(events)==len(spans) and
                           all(matches(e,t) for e,t in zip(events,targets(name,spans))))
            rows.append(dict(query=query,positive=bool(name),returned=bool(events),correct=correct,
                             events=list(map(brief,events)),branches=result["branches"]))
    return dict(counts=scored_counts(rows),rows=rows)


def genai():
    client = TestClient(api.app)
    compiler = []
    for prompt,expected in COMPILE:
        response = client.post("/sequence/compile",json={"query":prompt})
        if response.status_code == 422:
            compiler.append(dict(prompt=prompt, expected=expected, rejection=response.json(), exact_ast=False))
            continue
        response.raise_for_status()
        actual = response.json()["query"]
        compiler.append(dict(prompt=prompt,expected=expected,actual=actual,
                             exact_ast=temporal.parse(actual)==temporal.parse(expected)))
    return dict(compiler=compiler,qa=qa_cases(QA))


def judge_qa(answer, name, gold):
    cited = answer["citations"]
    locations = [bool(gold and matches(dict(c, name=name), targets(name, [gold[1:]])[0]))
                 for c in cited]
    correct_text = bool(gold and gold[0] in answer["answer"].casefold())
    return dict(citation_relevance=locations,
                correct=(bool(locations) and all(locations) and correct_text)
                if gold else (answer["abstained"] and not cited))


def qa_cases(cases):
    client = TestClient(api.app)
    qa = []
    for name,question,gold in cases:
        key = str(uuid5(NAMESPACE_URL,"inframe-eval/"+name))
        response = client.post("/qa",json={"query":question,"video_id":key})
        response.raise_for_status()
        answer = response.json()
        verify_citations(client,answer,key)
        qa.append(dict(question=question, name=name, positive=bool(gold), result=answer,
                       **judge_qa(answer, name, gold)))
    return qa


def run(root, output):
    ranker = Ranker.load(BASE/"ranker.json")
    validate(ranker)
    report = {"clip_sha256":{}, "ranker_sha256":sha256((BASE/"ranker.json").read_bytes()).hexdigest()}
    for split,files in SPLITS.items():
        paths = [root/split/name for name in files]
        report["clip_sha256"][split] = {p.name:sha256(p.read_bytes()).hexdigest() for p in paths}
        with indexed(paths, filenames=True,report=False):
            if split=="calibration":
                report[split]=calibrate()
                report[split]["secondary_qa"]=qa_cases(CAL_QA)
            else:
                floor = report["calibration"]["floor"]
                pool = speech_pool(TEST)
                report[split] = dict(ranking=rankings(ranker),speech_baseline=filter_report(pool,BASELINE),
                                     speech_selected=filter_report(pool,floor),sequence_baseline=sequences(BASELINE),
                                     sequence_selected=sequences(floor))
                report[split].update(genai())
        # Drop the query model before the next disposable index starts inference.
        with api.encoder.external_inference():
            pass
        output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf8")
        print(f"Saved {split}",flush=True)


def field_check(root, output):
    # Clip-level publisher labels do not establish the precise onset of a bird call.
    paths = [root/"sunbird.mp4",root/"heldout/table.mp4",root/"heldout/lesson.mp4"]
    queries = [("birdsong", "sunbird.mp4"), ("the sound of ocean surf", "table.mp4"),
               ("two people speaking to each other", "lesson.mp4")]
    with indexed(paths, filenames=True, report=False):
        rows = []
        for query, expected in queries:
            hits = search(api.encoder,query,5,"sound")
            rows.append(dict(query=query, expected=expected, hits=list(map(brief,hits)),
                             first_video_correct=bool(hits and hits[0]["name"]==expected)))
    output.write_text(json.dumps(rows, indent=2)+"\n", encoding="utf8")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--field-check", action="store_true")
    args=parser.parse_args()
    if args.field_check:
        field_check(args.root,args.output)
    else:
        run(args.root,args.output)
