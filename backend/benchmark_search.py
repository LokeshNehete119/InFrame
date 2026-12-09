"""Report local unified retrieval latency, model loading time and sampled RSS."""
import argparse
import json
from time import perf_counter

from .encoder import Encoder
from .evaluate import measurement
from .retrieval import universal


class MeasuredEncoder(Encoder):
    def __init__(self):
        super().__init__()
        self.loads = []

    def _load(self, kind):
        previous = self.kind
        start = perf_counter()
        super()._load(kind)
        if previous != kind:
            self.loads.append({"from":previous, "to":kind, "ms":round((perf_counter()-start)*1000)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("second_query")
    args = parser.parse_args()
    encoder = MeasuredEncoder()
    for name, query in [("first",args.query), ("repeat",args.query), ("new query",args.second_query)]:
        encoder.loads.clear()
        record = {"run":name}
        with measurement(record):
            hits = universal(encoder, query, 12)
        print(json.dumps({**record, "loads":encoder.loads, "moments":len(hits)}), flush=True)
