import logging
import psycopg
from .config import DATA
from .db import connect, video_lock
from .media import samples
from .stages import process

log = logging.getLogger(__name__)


def index(conn, video, encoder, stop):
    key = video["id"]
    directory = DATA / str(key)
    conn.execute("UPDATE videos SET status='processing', progress=0 WHERE id=%s", (key,))
    cached = {r["timestamp_ms"] for r in conn.execute("SELECT timestamp_ms FROM frames WHERE video_id=%s", (key,))}
    count = 0
    for ms, image in samples(directory / "video.mp4"):
        if stop.is_set():
            return
        thumb = directory / f"{ms}.jpg"
        if ms not in cached or not thumb.exists():
            image.save(thumb, quality=85)
        progress = min(99, int(ms / (video["duration"] * 10)))
        with conn.transaction():
            if ms not in cached:
                vector = encoder.encode(image=image)
                conn.execute("INSERT INTO frames VALUES (%s,%s,%s::vector)", (key, ms, str(vector)))
            conn.execute("UPDATE videos SET progress=%s WHERE id=%s", (progress, key))
        count += 1
    if count == 0:
        raise ValueError("No timestamped frames were decoded.")
    conn.execute("UPDATE videos SET status='ready', progress=100 WHERE id=%s", (key,))


def run(encoder, stop):
    while not stop.is_set():
        try:
            with connect() as conn:
                if conn.execute("SELECT pg_try_advisory_lock(738412, hashtext(current_schema()::text)) AS held").fetchone()["held"]:
                    conn.execute("UPDATE videos SET status='queued', progress=0 WHERE status='processing'")
                    conn.execute("UPDATE modality_jobs SET state='queued' WHERE state='processing'")
                    while not stop.is_set():
                        job = conn.execute("SELECT * FROM videos WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
                        if not job:
                            stage = conn.execute("""SELECT j.*, v.duration FROM modality_jobs j JOIN videos v
                                                    ON v.id=j.video_id WHERE j.state='queued'
                                                    ORDER BY v.created_at, j.mode LIMIT 1""").fetchone()
                            if not stage:
                                stop.wait(0.5)
                                continue
                            try:
                                with video_lock(conn, stage["video_id"]):
                                    if conn.execute("SELECT 1 FROM videos WHERE id=%s", (stage["video_id"],)).fetchone():
                                        process(conn, stage, DATA / str(stage["video_id"]) / "video.mp4", encoder, stop)
                            except psycopg.OperationalError:
                                raise
                            except Exception as exc:
                                log.exception("Failed %s job for %s", stage["mode"], stage["video_id"])
                                conn.execute("""UPDATE modality_jobs SET state='failed',error=%s
                                                WHERE video_id=%s AND mode=%s""",
                                             (str(exc)[:500], stage["video_id"], stage["mode"]))
                            continue
                        try:
                            with video_lock(conn, job["id"]):
                                if conn.execute("SELECT 1 FROM videos WHERE id=%s", (job["id"],)).fetchone():
                                    index(conn, job, encoder, stop)
                        except psycopg.OperationalError:
                            raise
                        except Exception as exc:
                            log.exception("Indexing failed for %s", job["id"])
                            conn.execute("UPDATE videos SET status='failed', error=%s WHERE id=%s",
                                         (str(exc)[:500], job["id"]))
        except psycopg.Error:
            log.exception("Database worker connection failed")
        stop.wait(2)
