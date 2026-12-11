"""Database-only scale stress using duplicated, genuinely indexed records in a disposable schema."""
import json
import os
import subprocess
import sys
from pathlib import Path
from statistics import median,quantiles
from time import perf_counter

from backend import db
from backend.encoder import Encoder
from backend.evaluate import indexed
from backend.retrieval import universal


def measure(encoder):
    universal(encoder,"using a computer",5)  # prime embeddings and PostgreSQL pages
    samples=[]
    for _ in range(20):
        start=perf_counter()
        universal(encoder,"using a computer",5)
        samples.append((perf_counter()-start)*1000)
    return dict(p50_ms=median(samples),p95_ms=quantiles(samples,n=100,method="inclusive")[94],samples_ms=samples)


def cold_worker(strategy):
    start = perf_counter()
    encoder = Encoder()
    from backend import retrieval
    from backend.fusion import fuse, weights_for
    if strategy == "baseline":
        weights = weights_for(None)
        results = fuse({m:retrieval.search(encoder,"using a computer",50,m) for m in weights},weights)[:5]
    else:
        results = universal(encoder,"using a computer",5)
    print(json.dumps(dict(request_s=perf_counter()-start, hits=[(h["name"],h["timestamp_ms"]) for h in results])))


def cold_process(strategy):
    start=perf_counter()
    cp=subprocess.run([sys.executable,"-m","evaluation.phase6b_scale","--cold",strategy],
                      env={**os.environ,"DATABASE_URL":db.DSN},capture_output=True,text=True,check=True)
    return dict(process_s=perf_counter()-start, **json.loads(cp.stdout))


def main():
    path=Path(".cache/phase6a/calibration/voice.mp4")
    with indexed([path],filenames=True,report=False),db.connect() as conn:
        encoder=Encoder()
        report={"1":measure(encoder)}
        seed=conn.execute("SELECT id FROM videos").fetchone()["id"]
        with conn.transaction():
            conn.execute("CREATE TEMP TABLE replicas AS SELECT gen_random_uuid() AS id FROM generate_series(1,99)")
            conn.execute("""INSERT INTO videos(id,name,duration,status,progress)
                SELECT r.id,v.name,v.duration,v.status,v.progress FROM replicas r CROSS JOIN videos v WHERE v.id=%s""",(seed,))
            conn.execute("""UPDATE modality_jobs j SET state=s.state,progress=s.progress FROM modality_jobs s, replicas r
                WHERE j.video_id=r.id AND s.video_id=%s AND j.mode=s.mode""",(seed,))
            for table,cols in (("frames","timestamp_ms,embedding"),("sound_windows","timestamp_ms,end_ms,embedding"),
                               ("speech_segments","timestamp_ms,end_ms,evidence,embedding"),("ocr_frames","timestamp_ms,evidence")):
                conn.execute(f"INSERT INTO {table}(video_id,{cols}) SELECT r.id,{cols} FROM replicas r CROSS JOIN {table} s WHERE s.video_id=%s",(seed,))
                conn.execute(f"ANALYZE {table}")
        report["100"]=measure(encoder)
        with encoder.external_inference():
            pass
        report["cold_process"]={strategy:cold_process(strategy) for strategy in ("baseline","resident_first")}
        report["rows"]={t:conn.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"]
                        for t in ("videos","frames","speech_segments","sound_windows","ocr_frames")}
    Path("evaluation/phase6b-scale.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    if sys.argv[1:2]==["--cold"]:
        cold_worker(sys.argv[2])
    else:
        main()
