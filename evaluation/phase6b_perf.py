"""Local performance replay against a disposable index. No production writes."""
import gc
import json
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from unittest.mock import patch

import psycopg

from backend import retrieval
from backend.encoder import Encoder
from backend.evaluate import indexed, measurement
from backend.fusion import weights_for, fuse
from backend.media import samples

A = Path(".cache/phase6a")
FILES = [A/"welcome.mp4", A/"voice.mp4", A/"sunbird.mp4",
         *(A/f"{name}.mp4" for name in ("5NV2Z","AKO6M","KVXJ9","VXJS4"))]
QUERIES = ["a person speaking", "a bird", "a doorway", "a computer",
           "walking outside", "a man sitting", "typing a message", "someone talking"]


def bench(optimized):
    encoder = Encoder()
    weights = weights_for(None)
    rows = []
    for phase, queries in (("uncached", QUERIES), ("cached", QUERIES)):
        for q in queries:
            row = dict(query=q, phase=phase, loads=0, load_s=0., encode_s=0., sql_s=0.)
            start_load, start_encode, execute = encoder._load, encoder.encode, psycopg.Connection.execute

            def load(kind):
                if encoder.kind != kind:
                    start = perf_counter()
                    start_load(kind)
                    row["load_s"] += perf_counter()-start
                    row["loads"] += 1
                else:
                    start_load(kind)

            def encode(*a,**kw):
                start = perf_counter()
                result = start_encode(*a,**kw)
                row["encode_s"] += perf_counter()-start
                return result

            def sql(conn,*a,**kw):
                start = perf_counter()
                result = execute(conn,*a,**kw)
                row["sql_s"] += perf_counter()-start
                return result

            with ExitStack() as stack:
                for obj,attr,fn in ((encoder,"_load",load),(encoder,"encode",encode),(psycopg.Connection,"execute",sql)):
                    stack.enter_context(patch.object(obj,attr,fn))
                with measurement(row):
                    lists = retrieval.candidates(encoder,q,50,weights) if optimized else {
                        m:retrieval.search(encoder,q,50,m) for m in weights}
                    hits = fuse(lists,weights)[:5]
            row["inference_s"] = row.pop("encode_s")-row["load_s"]
            row["hits"] = [(h["name"],h["timestamp_ms"]) for h in hits]
            rows.append(row)
    with encoder.external_inference():
        pass
    summary = {}
    for phase in ("uncached","cached"):
        group = [r for r in rows if r["phase"]==phase]
        times = [r["seconds"] for r in group]
        summary[phase] = dict(first_s=times[0],p50_s=median(times),
            p95_s=quantiles(times,n=100,method="inclusive")[94], peak_mib=max(r["peak_mib"] for r in group),
            **{k:sum(r[k] for r in group) for k in ("loads","load_s","inference_s","sql_s")})
    return dict(summary=summary,rows=rows)


def decode(path):
    from hashlib import sha256
    out = {}
    for shared in (False, True):
        digests = [sha256(),sha256()]
        start=perf_counter()
        if shared:
            for ms,source in samples(path,4096):
                for size,digest in zip((640,1280),digests):
                    image=source.copy()
                    image.thumbnail((size,size))
                    digest.update(image.tobytes())
        else:
            for size,digest in zip((640,1280),digests):
                for _,image in samples(path,size):
                    digest.update(image.tobytes())
        out["shared" if shared else "separate"]=dict(seconds=perf_counter()-start,hashes=[d.hexdigest() for d in digests])
    return out


if __name__=="__main__":
    report={"decode":decode(FILES[0])}
    buf=StringIO()
    with redirect_stdout(buf), indexed(FILES,filenames=True):
        report["index"]=[json.loads(line) for line in buf.getvalue().splitlines()]
        for method in ("baseline","resident_first"):
            gc.collect()
            report[method]=bench(method!="baseline")
    assert [r["hits"] for r in report["baseline"]["rows"]]==[r["hits"] for r in report["resident_first"]["rows"]]
    Path("evaluation/phase6b-performance.json").write_text(json.dumps(report,indent=2)+"\n")
