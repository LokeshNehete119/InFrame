import pytest
from backend.fusion import affinity, fuse, weights_for
from backend.ranking_eval import Dataset, Target, metrics, train
from backend.ranker import features, FEATURES, Ranker


def hit(mode, ms, end=None, video="a", score=None, evidence=None):
    return dict(modality=mode, timestamp_ms=ms, end_ms=end, video_id=video, name=video,
                score=score, evidence=evidence, thumbnail_ms=None)


def test_alignment_and_single_vote():
    lists = {"visual":[hit("visual",4000,score=.01),hit("visual",6000,score=.99)],
             "sound":[hit("sound",0,10000)],"speech":[hit("speech",3500,5500,evidence="hello")],
             "ocr":[hit("ocr",4000,evidence="EXIT")]}
    moment, = fuse(lists)
    assert moment["rrf_score"] == pytest.approx(4/61)
    assert len(moment["items"]) == 5
    assert sum(item["contributes"] for item in moment["items"]) == 4
    assert moment["end_ms"] is None
    assert {(h["timestamp_ms"],h["end_ms"]) for h in moment["items"]} >= {(0,10000),(4000,None),(3500,5500)}
    assert len(features(moment))==len(FEATURES)
    assert affinity(hit("sound",0,10000),hit("visual",10000)) is None


def test_repetition_missing_sources_and_video_boundaries():
    lists = {"visual":[hit("visual",t) for t in (0,2000,4000,6000)] + [hit("visual",0,video="b")]}
    moments = fuse(lists)
    assert len(moments)==3
    assert all(len({e["video_id"] for e in m["items"]})==1 for m in moments)
    assert all(m["rrf_score"]<=1/61 for m in moments)
    assert fuse({}) == []


def test_false_ocr_receives_only_one_vote_and_weights_control_order():
    lists = {"ocr":[hit("ocr",30000,evidence="EXIT"),hit("ocr",32000,evidence="EXIT")],
             "visual":[hit("visual",0,score=-.2)],"sound":[hit("sound",0,10000,score=-.1)]}
    assert fuse(lists)[0]["timestamp_ms"]==0
    assert fuse(lists,{"ocr":3})[0]["timestamp_ms"]==30000
    assert len(fuse(lists,{"ocr":0}))==1
    # Consensus ranks available evidence even on an irrelevant query.
    assert metrics(fuse(lists),[],5)=={"false_return":1}


@pytest.mark.parametrize("weights",[{"visual":-1},{"ocr":float("nan")},{"fake":1},dict.fromkeys(("visual","speech","ocr","sound"),0)])
def test_invalid_weights(weights):
    with pytest.raises(ValueError):
        weights_for(weights)


def test_metrics_and_leakage_gate():
    targets=[Target(video="a",start_ms=10000,end_ms=18000),Target(video="a",start_ms=30000,end_ms=33000)]
    rows=[hit("visual",0),hit("visual",12000),hit("visual",14000)]
    assert metrics(rows,targets,3)=={"recall":.5,"mrr":.5,"localized":0}
    with pytest.raises(ValueError, match="crosses splits"):
        Dataset(videos={"a":{"group":"original","split":"train"},"b":{"group":"original","split":"test"}},judgments=[])
    with pytest.raises(ValueError, match="human-reviewed"):
        train(Dataset(videos={},judgments=[]),None)


def test_optional_ranker_keeps_modality_features_and_evidence():
    # A fixed coefficient isolates the scoring contract; this fixture fits no model.
    baseline = fuse({"visual":[hit("visual",0,score=.8)],
                     "speech":[hit("speech",10000,13000,score=.25,evidence="dialogue")]})
    coef = [0.] * len(FEATURES)
    coef[FEATURES.index("speech_cosine")] = 1.
    ranker = Ranker(dict(features=FEATURES, rrf_k=60, coefficients=coef,
                         train_groups=["development"], train_videos=["dev.mp4"]))
    ranked = ranker.sort(baseline)
    assert ranked[0]["timestamp_ms"] == 10000
    assert ranked[0]["rerank_score"] == .25
    assert ranked[0]["items"][0]["evidence"] == "dialogue"
    assert baseline[0]["timestamp_ms"] == 0


def test_published_review_cannot_label_another_video():
    record = dict(query="open door",split="train",provenance="source_review",reviewer="dataset annotators",
                  reviewed_video="first.mp4",targets=[{"video":"second.mp4","start_ms":0,"end_ms":5000}])
    videos = {name:{"group":name,"split":"train"} for name in ("first.mp4","second.mp4")}
    with pytest.raises(ValueError,match="outside the reviewed video"):
        Dataset(videos=videos,judgments=[record])


def test_release_ranker_is_disjoint_from_reference_test():
    import json
    from backend.config import ROOT
    directory = ROOT / "evaluation"
    corpus = Dataset.model_validate_json((directory / "phase3.json").read_text(encoding="utf8"))
    artifact = json.loads((directory / "ranker.json").read_text(encoding="utf8"))
    ranker = Ranker(artifact)
    assert ranker.train_groups.isdisjoint(v.group for v in corpus.videos.values() if v.split=="test")
    assert ranker.train_videos.isdisjoint(n for n,v in corpus.videos.items() if v.split=="test")
    counts = artifact["training_counts"]
    assert min(counts["positive"],counts["negative"],counts["queries"]) >= 20
    assert any(ranker.coef)


def test_candidates_visit_resident_model_first_and_keep_public_order(monkeypatch):
    from types import SimpleNamespace
    from backend import retrieval
    calls = []
    def search(encoder, query, depth, mode, video_ids=None):
        calls.append(mode)
        return [mode]
    monkeypatch.setattr(retrieval, "search", search)
    rows = retrieval.candidates(SimpleNamespace(kind="sound"), "waves", 5, {"visual":1,"speech":1,"sound":1,"ocr":0})
    assert calls == ["sound","visual","speech"]
    assert list(rows) == ["visual","speech","sound"]
