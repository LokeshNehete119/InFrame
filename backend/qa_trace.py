"""Opt-in local evaluation traces. Each request owns its own file and context."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import logging
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

active = ContextVar("qa_trace", default=None)


@contextmanager
def request_trace(question, video_id):
    if os.getenv("INFRAME_QA_TRACE") != "1":
        yield None
        return
    record = {"question": question, "video_id": video_id, "calls": [], "selected": [], "candidates": [],
              "retrieval_ms": 0, "generation_ms": 0, "verification_ms": 0}
    token = active.set(record)
    start = perf_counter()
    try:
        yield record
    except Exception as exc:
        record["error_type"] = type(exc).__name__
        raise
    finally:
        active.reset(token)
        record["total_ms"] = round((perf_counter()-start)*1000)
        try:
            directory = Path(__file__).resolve().parents[1]/".cache"/"qa-traces"
            directory.mkdir(parents=True, exist_ok=True)
            (directory/f"{uuid4()}.json").write_text(json.dumps(record, default=str), encoding="utf8")
        except OSError:
            logging.getLogger(__name__).warning("Could not save local evaluation trace")
