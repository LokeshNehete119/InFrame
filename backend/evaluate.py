"""Measure production indexing and search on supplied footage in a disposable schema."""
import argparse
from contextlib import contextmanager
import gc
import json
from pathlib import Path
import shutil
import tempfile
from threading import Event, Thread
import time
from uuid import NAMESPACE_URL, uuid4, uuid5

import psutil
from psycopg import sql
from psycopg.conninfo import make_conninfo

from . import db, worker
from .encoder import Encoder
from .media import inspect_video
from .retrieval import search
from .stages import process


@contextmanager
def measurement(record):
    root = psutil.Process()
    done = Event()
    peak = 0

    def sample():
        nonlocal peak
        while True:
            total = root.memory_info().rss
            for child in root.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            peak = max(peak, total)
            if done.wait(0.05):
                break

    sampler = Thread(target=sample)
    sampler.start()
    start = time.perf_counter()
    try:
        yield
    finally:
        record["seconds"] = round(time.perf_counter() - start, 3)
        done.set()
        sampler.join()
        record["peak_mib"] = round(peak / 2**20)


@contextmanager
def indexed(paths, *, filenames=False, report=True):
    schema = "eval_" + uuid4().hex
    original_dsn, original_data = db.DSN, worker.DATA
    with tempfile.TemporaryDirectory() as temp, db.connect() as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            db.DSN = make_conninfo(original_dsn, options=f"-c search_path={schema},public")
            worker.DATA = Path(temp)
            db.initialize()
            with db.connect() as conn:
                for path in paths:
                    duration = inspect_video(path)
                    key = uuid5(NAMESPACE_URL, "inframe-eval/" + path.name) if filenames else uuid4()
                    folder = Path(temp) / str(key)
                    folder.mkdir()
                    shutil.copyfile(path, folder / "video.mp4")
                    video = conn.execute("INSERT INTO videos(id,name,duration) VALUES (%s,%s,%s) RETURNING *",
                                         (key, path.name if filenames else path.stem, duration)).fetchone()
                    for mode in ("visual", "ocr", "speech", "sound"):
                        encoder = Encoder()
                        result = {"operation": "index", "mode": mode, "file": path.name, "duration": duration}
                        with measurement(result):
                            if mode == "visual":
                                worker.index(conn, video, encoder, Event())
                            else:
                                process(conn, {"video_id": key, "mode": mode, "duration": duration, "cursor_ms": -1},
                                        path, encoder, Event())
                        if report:
                            print(json.dumps(result), flush=True)
                        del encoder
                        gc.collect()
            yield
        finally:
            db.DSN, worker.DATA = original_dsn, original_data
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def evaluate(paths, queries):
    with indexed(paths):
        for mode, query in queries:
            encoder = Encoder()
            for run in ("first", "repeat"):
                result = {"operation": "search", "mode": mode, "query": query, "run": run}
                with measurement(result):
                    hits = search(encoder, query, 3, "speech" if mode == "phrase" else mode, mode == "phrase")
                result["hits"] = [{k: h[k] for k in ("name","timestamp_ms","end_ms","evidence","score")} for h in hits]
                print(json.dumps(result), flush=True)
            del encoder
            gc.collect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--query", nargs=2, action="append", metavar=("MODE","TEXT"), default=[])
    args = parser.parse_args()
    evaluate(args.files, args.query)
