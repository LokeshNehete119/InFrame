"""Score text search by occurrence in the annotated interval using InFrame's literal matching rule."""
import json
import sys
from pathlib import Path

EDIT = {
    "FREE RAW": (17750, 18500), "PRACTICE": (19500, 20250),
    "SAMPLE EDIT": (25750, 26750), "20 Years": (57000, 59000),
    "Subscribe": (71000, 73000), "Subscribed": (73500, 75000),
    "International Space Station": None,
}
TROPHIES = {
    "KUDOS": (0, 4032), "PRIZE": (0, 4032), "WINNER": (0, 4032),
    "International Space Station": None, "Subscribe": None, "FREE RAW": None,
}


def score(folder, cases):
    groups = json.loads((folder / "groups.json").read_text())
    groups = {k: set(groups[k]) for k in ("periodic", "hybrid", "dense")}
    for interval in (500, 1000):
        first = {}
        for ms in sorted(groups["dense"]):
            first.setdefault(ms // interval, ms)
        groups[f"{interval}ms"] = set(first.values())
    groups["combined"] = groups["dense"] | groups["hybrid"]
    results = {}
    for engine in ("tess", "paddle"):
        rows = [json.loads(line) for line in (folder / f"{engine}.jsonl").read_text(encoding="utf8").splitlines()]
        if {r[0] for r in rows} != groups["combined"]:
            raise ValueError(f"Incomplete {engine} run")
        for name, times in groups.items():
            hits = {}
            for query, interval in cases.items():
                matched = [ms for ms, text, *_ in rows if ms in times and query.lower() in text.lower()]
                if interval:
                    hits[query] = next((ms for ms in matched if interval[0] <= ms <= interval[1]), None)
                else:
                    hits[query] = matched
            results[f"{engine}/{name}"] = {
                "hits": hits, "frames": len(times),
                "ocr_seconds": round(sum(r[2] for r in rows if r[0] in times), 2),
                "process_tree_peak_mib": round(max(r[3] for r in rows)/2**20, 1),
            }
    return results


if __name__ == "__main__":
    print(json.dumps({"editing":score(Path(sys.argv[1]), EDIT),
                      "trophies":score(Path(sys.argv[2]), TROPHIES)}, indent=2))
