"""Compare dense controlled graph scaling and real retrieval separately."""
from statistics import median
from time import perf_counter
from .temporal import Link, solve

if __name__ == "__main__":
    for n in (10,25,50,100):
        layers = [[dict(video_id="one", modality="visual",timestamp_ms=(j*4+i)*100,end_ms=None)
                   for j in range(n)] for i in range(4)]
        timings = []
        for _ in range(5):
            start = perf_counter()
            paths, edges = solve(layers,[Link("BEFORE",None)]*3,5,.01)
            timings.append((perf_counter()-start)*1000)
        print(n, "per layer;", edges, "edges;", round(median(timings),2), "ms median")
    from .encoder import Encoder
    from .temporal import sequence_search
    encoder = Encoder()
    for run in ("first","repeat"):
        result = sequence_search(encoder,'visual:"rocket" BEFORE WITHIN 12 SECONDS sound:"rumbling"',5,25,.01)
        print(run,{k:v for k,v in result.items() if k!="matches"},flush=True)
