"""Run once per cached clip in the isolated RapidOCR environment."""
import json
import sys
from pathlib import Path
from time import perf_counter

start = perf_counter()
import psutil
from backend.ocr import load_rapid, rapid_text

folder = Path(sys.argv[1])
times = {}
for ms in sorted(json.loads((folder / "groups.json").read_text())["dense"]):
    times.setdefault(ms // 500, ms)
ocr = load_rapid()
with (folder / "rapid.partial").open("w", encoding="utf8") as stream:
    for ms in times.values():
        text = rapid_text(ocr, str(folder / f"{ms}.png"))
        print(json.dumps([ms, text]), file=stream, flush=True)
(folder / "rapid.partial").replace(folder / "rapid.jsonl")
print(json.dumps({"frames": len(times), "seconds": perf_counter()-start,
                  "peak_mib": psutil.Process().memory_info().peak_wset / 2**20}))
