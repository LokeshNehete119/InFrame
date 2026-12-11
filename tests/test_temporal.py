from itertools import product
import random
import pytest
from backend.temporal import parse, solve, edge, Link


def node(ms,end=None,video="a",mode="visual"):
    return dict(timestamp_ms=ms,end_ms=end,video_id=video,modality=mode)


def test_boundaries():
    p=node(10)
    window=node(0,10,mode="sound")
    assert edge(window,p,Link("BEFORE",0))==0
    assert edge(p,window,Link("AFTER",0))==0
    assert edge(window,p,Link("OVERLAPS",None)) is None
    assert edge(window,node(0),Link("OVERLAPS",0))==0
    assert edge(p,p,Link("AND",None)) is None
    assert edge(p,node(20),Link("BEFORE",10))==10
    assert edge(p,node(20),Link("BEFORE",9)) is None
    assert edge(p,node(20,video="b"),Link("BEFORE",None)) is None
    assert solve([[p],[]],[Link("AND",None)],2,0)==([],0)


def test_language():
    q=parse('ocr:"OR" BEFORE WITHIN 1.250 SECONDS sound:"bell" AND visual:"door" OR speech:"open" AFTER all:"bell"')
    assert len(q)==2 and q[0].links[0]==Link("BEFORE",1250)
    assert parse('ocr:"A" WITHIN 0 SECONDS ocr:"B"')[0].links==(Link("AND",0),)


def test_sequence_filters_each_source_before_fusion(monkeypatch):
    from backend import retrieval
    from backend.temporal import Event, event_hits, thresholds

    def ranked(encoder, text, limit, mode, **options):
        row = dict(node(0, mode=mode), name="video", evidence=None)
        if mode == "ocr":
            return [dict(row, score=None, evidence=text)]
        floor = thresholds()[mode]
        return [dict(row, score=floor), dict(row, score=floor - .001, timestamp_ms=100)]

    monkeypatch.setattr(retrieval, "search", ranked)
    hit, = event_hits(None, Event("all", "rocket"), 10)
    assert len(hit["items"]) == 4
    assert set(hit["contributions"]) == {"speech", "ocr", "visual", "sound"}
    assert all(item["timestamp_ms"] == 0 for item in hit["items"])


@pytest.mark.parametrize("q",['ocr:"a"','ocr:"a" BEFORE','visual:bike BEFORE sound:"bell"',
    'all:"a" OR all:"b"','all:"a" BEFORE AFTER all:"b"','all:"a" WITHIN -2 SECONDS all:"b"'])
def test_reject(q):
    with pytest.raises(ValueError): parse(q)


def test_top_k_against_exhaustive():
    rng=random.Random(42)
    for _ in range(80):
        layers=[[node(t,t+2 if i%2 else None,rng.choice("ab")) for t in rng.sample(range(12),5)] for i in range(4)]
        links=[Link(rng.choice(["BEFORE","AFTER","AND","OVERLAPS"]),rng.choice([3,None])) for _ in range(3)]
        expected=[]
        for path in product(range(5),repeat=4):
            cost=-1/(path[0]+1)
            for i,link in enumerate(links,1):
                gap=edge(layers[i-1][path[i-1]],layers[i][path[i]],link)
                if gap is None: break
                cost+=.01*gap/1000-1/(path[i]+1)
            else: expected.append((cost,path))
        assert solve(layers,links,4,.01)[0]==sorted(expected)[:4]


def test_known_repeated_sequence_multiple_paths():
    visits = [node(0),node(2000),node(4000)]
    layers = [visits,visits,visits]
    links = [Link("BEFORE",2000),Link("BEFORE",2000)]
    assert [path for _,path in solve(layers,links,5,0)[0]] == [(0,1,2)]
    assert len(solve(layers[:2],links[:1],5,0)[0]) == 2
    assert solve([[node(1000)],[node(0)]],[Link("BEFORE",None)],3,0)[0] == []


def test_repeat_uses_distinct_occurrences_and_preserves_boundary_frames(monkeypatch):
    from backend import temporal
    rows = [node(ms) for ms in (0, 2000, 6000, 12000, 14000)]
    monkeypatch.setattr(temporal, "event_hits", lambda *args: rows)
    result = temporal.sequence_search(None, 'visual:"bus" BEFORE WITHIN 6 SECONDS visual:"bus"', 5, 50, .01)
    assert [[e["timestamp_ms"] for e in path["events"]] for path in result["matches"]] == [[6000,12000]]
    different = temporal.sequence_search(None, 'visual:"bus" BEFORE visual:"passenger"', 1, 50, .01)
    assert different["matches"][0]["events"][1]["timestamp_ms"] == 2000
