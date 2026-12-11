"""Run each split independently. Gold intervals use publisher captions and source-frame review."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from backend import api, db, qa, temporal
from backend.audio import windows
from backend.evaluate import indexed
from backend.ranking_eval import metrics
from backend.retrieval import search
from evaluation.phase6 import targets
from evaluation.phase6_labels import CAL, QA
from evaluation.phase6b_prepare import FILM, STA

A = Path(".cache/phase6a")
FRESH = [
    ("speech","using a keyboard to move around a website",FILM.name,[(9280,12720)]),
    ("speech","short term problems moving",FILM.name,[(16160,19340)]),
    ("speech","a mouse that has stopped working",FILM.name,[(6300,9260),(21600,23580)]),
    ("speech","software must work using keys",FILM.name,[(25580,29520)]),
    ("speech","repairing a wireless keyboard",None,[]),
    ("speech","where can I buy a mouse",None,[]),
]


def speech(labels):
    rows = []
    for _,query,name,spans in labels:
        # Small-library prototype. Fetch the entire eligible corpus to give
        # lexical matching an independent candidate list, including cosine misses.
        hits=search(api.encoder,query,10000,"speech")
        vectorizer=TfidfVectorizer(stop_words="english",sublinear_tf=True)
        matrix=vectorizer.fit_transform([h["evidence"] for h in hits])
        lexical=(matrix @ vectorizer.transform([query]).T).toarray().ravel()
        ranked=sorted((i for i in range(len(hits)) if lexical[i]>0),key=lambda i:-lexical[i])
        votes={i:1/(60+r) for r,i in enumerate(ranked,1)}
        hybrid=sorted(range(len(hits)),key=lambda i:-(1/(61+i)+votes.get(i,0)))
        gold=targets(name,spans)
        row={"query":query}
        tokens=set(vectorizer.build_analyzer()(query))
        for method,order in (("semantic",list(range(len(hits)))),("hybrid",hybrid)):
            ordered=[hits[i] for i in order]
            accepted=[h for h in ordered if h["score"]>=temporal.thresholds()["speech"]
                      or query.casefold() in h["evidence"].casefold()
                      or (method=="hybrid" and len(tokens)>=2
                          and tokens.issubset(vectorizer.build_analyzer()(h["evidence"])))]
            row[method]=dict(top=ordered[0]["evidence"],ranking=metrics(ordered,gold,5),
                             gated=metrics(accepted,gold,1))
        rows.append(row)
    return rows


def repeated(query, video, spans):
    # Use video-scoped candidates to isolate each independently judged recording.
    key=uuid5(NAMESPACE_URL,"inframe-eval/"+video)
    def scoped(*args,**kwargs):
        return search(*args,**kwargs,video_ids=[key])
    def baseline(layers, links, k, penalty, repeated=None):
        return original(layers,links,k,penalty)
    original=temporal.solve
    row=dict(query=query,video=video,spans=spans)
    with patch("backend.retrieval.search",scoped):
        for mode,solver in (("baseline",baseline),("distinct",original)):
            with patch.object(temporal,"solve",solver):
                result=temporal.sequence_search(api.encoder,query,1,50,.01)
            stamps=[e["timestamp_ms"] for e in result["matches"][0]["events"]] if result["matches"] else []
            row[mode]=dict(stamps=stamps,correct=(not stamps if not spans else len(stamps)==len(spans)
                    and all(lo<=stamp<hi for stamp,(lo,hi) in zip(stamps,spans))))
    return row


def trace(name, question):
    key=uuid5(NAMESPACE_URL,"inframe-eval/"+name)
    calls=[]
    generate=qa.generate
    def observe(encoder,system,content,schema):
        result=generate(encoder,system,content,schema)
        calls.append(dict(stage=schema.__name__,inputs=json.loads(content),output=result.model_dump()))
        return result
    with patch.object(qa,"generate",observe):
        response=TestClient(api.app).post("/qa",json=dict(video_id=str(key),query=question))
        response.raise_for_status()
    with db.connect() as conn:
        stored={mode:conn.execute(f"SELECT timestamp_ms,evidence FROM {table} WHERE video_id=%s ORDER BY timestamp_ms",
                                  (key,)).fetchall() for mode,table in
                (("speech","speech_segments"),("ocr","ocr_frames"))}
    return dict(question=question,stored=stored,calls=calls,result=response.json())


def empty_qa(video):
    from backend.encoder import Encoder
    key=uuid5(NAMESPACE_URL,"inframe-eval/"+video)
    question="Which telephone number does the narrator give?"
    result={}
    for strategy in ("eager","text_first"):
        encoder=Encoder()
        start=perf_counter()
        if strategy=="eager":
            # This silent fixture has no matching text. These were the two
            # discarded searches on the previous path; the text SQL runs once.
            for mode in ("visual","sound"):
                search(encoder,question,12,mode,video_ids=[key])
        evidence=qa.retrieve(encoder,question,key)
        assert not evidence
        result[strategy]=dict(seconds=perf_counter()-start,encodings=encoder.query_vector.cache_info().misses)
        with encoder.external_inference():
            pass
    return result


def transcribe(path):
    # Same production decode and VAD, only the decoder search width differs.
    from backend.encoder import Encoder
    encoder=Encoder()
    encoder._load("whisper")
    report={}
    for width in (1,5):
        sentences=[]
        for ms,audio in windows(path,16000,30):
            segments,_=encoder.model.transcribe(audio,beam_size=width,vad_filter=True,condition_on_previous_text=False)
            sentences.extend([ms+round(s.start*1000),s.text.strip()] for s in segments)
        report[str(width)]=sentences
    with encoder.external_inference():
        pass
    return report


def main(split):
    if split=="diagnosis":
        # Recreate the Phase 6A input and retrieval order solely for fault localization.
        files=[A/"heldout/lesson.mp4"]
    elif split=="cal":
        files=list((A/"calibration").glob("*.mp4"))
    else:
        files=[FILM,STA]
    report={}
    with indexed(files,filenames=True,report=False):
        if split=="diagnosis":
            report["qa"]=[trace(name,q) for name,q,_ in QA[:2]]
        else:
            report["speech"]=speech(CAL if split=="cal" else FRESH)
            if split=="cal":
                cases=[('ocr:"Voice Recognition" BEFORE ocr:"Voice Recognition"',"voice.mp4",[])]
            else:
                cases=[('ocr:"Compatibility" BEFORE ocr:"Compatibility"',FILM.name,[]),
                       ('ocr:"Keyboard" BEFORE ocr:"Keyboard"',FILM.name,[(1000,5000),(37000,48000)]),
                       ('ocr:"for tips and information" BEFORE ocr:"for tips and information"',FILM.name,[]),
                       ('visual:"a person sitting in a chair" BEFORE visual:"a person sitting in a chair"',STA.name,[])]
            report["repeat"]=[repeated(*args) for args in cases]
            with api.encoder.external_inference():
                pass
            if split=="cal":
                report["empty_qa"]=empty_qa("entry.mp4")
            if split=="fresh":
                report["repeat"][0]["annotation_review"] = (
                    "Excluded from primary metrics. Original reference expected two occurrences. "
                    "Full-resolution review shows Compatibility on the title and Compatability on the end card.")
                report["repeat"][1]["annotation_review"] = (
                    "Supplementary post-review literal present on both cards. Excluded from primary metrics.")
                report["qa"]=[trace(FILM.name,q) for q in ("What do many people use to navigate websites?",
                             "What brand of keyboard is recommended?")]
    if split!="diagnosis":
        with api.encoder.external_inference():
            pass
        report["asr"]=transcribe(A/"calibration/voice.mp4" if split=="cal" else FILM)
    Path(f"evaluation/phase6b-{split}.json").write_text(json.dumps(report,indent=2,default=str)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("split",choices=["diagnosis","cal","fresh"])
    main(parser.parse_args().split)
