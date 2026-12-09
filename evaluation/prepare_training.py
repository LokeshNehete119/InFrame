"""Select human-checked source intervals before running retrieval; fetch only the selected media."""
import argparse
from collections import defaultdict
import json
import zlib
from pathlib import Path
from zipfile import ZipFile

import av
from huggingface_hub import HfFileSystem


REPOSITORY = "datasets/jwnt4/charades-sta-test@64f4545c5c6d15e0983ca50d7af0ec3282b79e33"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("media", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.media.mkdir(parents=True, exist_ok=True)
    data = json.loads(Path(__file__).with_name("phase3.json").read_text(encoding="utf8"))
    fs = HfFileSystem()
    text = fs.read_text(REPOSITORY + "/charades_sta_test.txt")
    events = defaultdict(dict)
    query_spans = defaultdict(set)
    for line in text.splitlines():
        span, query = line.split("##", 1)
        video, start, end = span.split()
        filename = video + ".mp4"
        if filename not in data["videos"]:
            bounds = (round(float(start)*1000), round(float(end)*1000))
            events[filename].setdefault(bounds, query.strip())
            query_spans[filename, query.strip().casefold()].add(bounds)
    # Deterministic selection by annotation density, independent of any model output.
    selected = sorted(events, key=lambda name: (-len(events[name]), name))[:10]
    seen = {j["query"].casefold() for j in data["judgments"]}
    with fs.open(REPOSITORY + "/videos.zip", "rb", block_size=1024**2) as remote, ZipFile(remote) as archive:
        archive_paths = {Path(p).name:p for p in archive.namelist()}
        for name in selected:
            path = args.media / name
            entry = archive.getinfo(archive_paths[name])
            if not path.is_file() or zlib.crc32(path.read_bytes()) != entry.CRC:
                path.write_bytes(archive.read(entry))
            with av.open(str(path)) as container:
                duration_ms = round(container.duration / 1000)
            data["videos"][name] = {"split":"train", "group":"charades-" + path.stem.lower()}
            for _, query in sorted(events[name].items()):
                if query.casefold() in seen:
                    continue
                spans = sorted(query_spans[name, query.casefold()])
                if any(start < 0 or end > duration_ms or start >= end for start, end in spans):
                    continue
                seen.add(query.casefold())
                data["judgments"].append({
                    "query":query, "split":"train", "provenance":"source_review",
                    "reviewer":"Charades-STA authors", "reviewed_video":name,
                    "targets":[{"video":name, "start_ms":start, "end_ms":end}
                               for start,end in spans],
                })
            print(name, flush=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
