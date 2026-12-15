"""Preview or atomically publish previously validated OCR for one indexed video."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
from uuid import UUID

from .config import DATA
from .db import connect


def staged_rows(video_id, directory, rapid=False):
    manifest = json.loads((directory / "groups.json").read_text())
    with (DATA / str(video_id) / "video.mp4").open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != manifest["source_sha256"]:
            raise ValueError("Staging data belongs to a different original.")
    expected = set(manifest["dense"]) | set(manifest["hybrid"])
    if rapid:
        first = {}
        for ms in sorted(manifest["dense"]):
            first.setdefault(ms // 500, ms)
        expected = set(first.values())
    rows = {}
    with (directory / ("rapid.jsonl" if rapid else "paddle.jsonl")).open(encoding="utf8") as stream:
        for line in stream:
            ms, text, *_ = json.loads(line)
            if ms not in expected or ms in rows or not isinstance(text, str):
                raise ValueError("Inconsistent staged OCR timestamps or text.")
            rows[ms] = text.strip()
    if not expected or rows.keys() != expected or not any(rows.values()):
        raise ValueError("Incomplete or empty OCR rebuild.")
    return [(video_id, ms, text) for ms, text in rows.items() if text]


def rebuild(video_id, directory, apply=False, rapid=False):
    rows = staged_rows(video_id, directory, rapid)
    with connect() as conn, conn.transaction():
        state = conn.execute("""SELECT state FROM modality_jobs
            WHERE video_id=%s AND mode='ocr' FOR UPDATE""", (video_id,)).fetchone()
        if not state or state["state"] != "ready":
            raise ValueError("A completed OCR index is required.")
        if apply:
            conn.execute("DELETE FROM ocr_frames WHERE video_id=%s", (video_id,))
            with conn.cursor() as cursor:
                cursor.executemany("INSERT INTO ocr_frames(video_id,timestamp_ms,evidence) VALUES (%s,%s,%s)", rows)
    print(f"{'Published' if apply else 'Validated'} {len(rows)} OCR rows for {video_id}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video_id", type=UUID)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rapid", action="store_true", help="Use half-second RapidOCR results")
    args = parser.parse_args()
    rebuild(args.video_id, args.directory, args.apply, args.rapid)
