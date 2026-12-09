"""Run from the root: python -m evaluation.sequence_quality .cache/charades"""
import json
import sys
from pathlib import Path
from backend.evaluate import indexed
from backend.encoder import Encoder
from backend.retrieval import search
from backend.temporal import parse, solve, sequence_search, thresholds as load_thresholds

# Targets are named source files and half-open intervals for event starts.
FILM = "wai-captions.mp4"
FIELD = "field-audio.mp4"
PHOTO = "AMT7R.mp4"
CALIBRATION = {
    "visual":[("a person is putting a picture onto the wall.", PHOTO, 4300,12500),
              ("a giraffe on a skateboard",PHOTO,0,0)],
    "speech":[("captions make videos accessible",FILM,21300,25300),
              ("subtitles improve accessibility",FILM,21300,25300),
              ("viewers in noisy surroundings",FILM,25300,30000),
              ("a recipe for pumpkin soup",FILM,0,0)],
    "sound":[("recording of a dog barking",FIELD,0,10000),("rain falling",FIELD,10000,20000),
             ("a helicopter taking off",FIELD,0,0)]
}
CASES = [
 ('sound:"barking dog" BEFORE sound:"rainstorm"', FIELD, [(0,10000),(10000,20000)]),
 ('speech:"accessible" BEFORE ocr:"more information on Video Captions"', FILM, [(21000,25300),(39000,48000)]),
 ('speech:"watching movies in noisy places" BEFORE ocr:"more information on Video Captions"', FILM, [(25300,30000),(39000,48000)]),
 ('sound:"rainstorm" BEFORE sound:"barking dog"', None, []),
 ('sound:"a ringing telephone" BEFORE sound:"rainstorm"', None, []),
 ('speech:"instructions for baking bread" BEFORE ocr:"more information on Video Captions"',None,[]),
 ('visual:"a polar bear on sea ice" BEFORE ocr:"more information on Video Captions"',None,[]),
]


def run():
    encoder = Encoder()
    thresholds = {}
    for mode, labels in CALIBRATION.items():
        examples = []
        for query,file,lo,hi in labels:
            for hit in search(encoder,query,500,mode):
                if hit["name"] == file:
                    examples.append((hit["score"],lo <= hit["timestamp_ms"] < hi))
        positives = sum(label for _,label in examples)
        assert positives and positives < len(examples)
        def objective(t):
            accepted = [label for score,label in examples if score>=t]
            tp = sum(accepted)
            return (1.25*tp/(.25*positives+len(accepted)),t)
        cutoff = max((score for score,_ in examples),key=objective)
        below = max((s for s,_ in examples if s < cutoff), default=cutoff)
        thresholds[mode] = (below + cutoff)/2
        print(mode, positives, len(examples)-positives, thresholds[mode],flush=True)
    path = Path("evaluation/sequence-thresholds.json")
    path.write_text(json.dumps(thresholds,indent=2)+"\n")
    load_thresholds.cache_clear()
    for filtered in (False,True):
        tp=fp=fn=negative_returns=0
        for query,name,windows in CASES:
            chain, = parse(query)
            if filtered:
                hits=sequence_search(encoder,query,1,25,.01)["matches"]
                events=hits[0]["events"] if hits else []
            else:
                layers=[search(encoder,e.text,25,e.mode) for e in chain.events]
                paths,_=solve(layers,chain.links,1,.01)
                events=[layers[i][j] for i,j in enumerate(paths[0][1])] if paths else []
            correct=bool(name and events and all(h["name"]==name and lo<=h["timestamp_ms"]<hi
                         for h,(lo,hi) in zip(events,windows)))
            tp+=correct
            fp+=bool(events) and not correct
            fn+=bool(name) and not correct
            negative_returns+=not name and bool(events)
            print(filtered,query,[(h["name"],h["timestamp_ms"]) for h in events],flush=True)
        print("filtered",filtered,"TP FP FN negative-returns",tp,fp,fn,negative_returns,flush=True)


if __name__=="__main__":
    root=Path(sys.argv[1])
    with indexed([root/n for n in (PHOTO,FILM,FIELD)],filenames=True,report=False):
        run()
