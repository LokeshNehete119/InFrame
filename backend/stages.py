from .audio import windows, NoAudio
from .media import samples
from .ocr import recognize


def process(conn, job, path, encoder, stop):
    key, mode = job["video_id"], job["mode"]
    duration_ms = max(1, round(job["duration"] * 1000))

    def checkpoint(ms, fraction):
        conn.execute("""UPDATE modality_jobs SET cursor_ms=%s, progress=%s
                        WHERE video_id=%s AND mode=%s""",
                     (ms, min(99, int(fraction * 100)), key, mode))

    conn.execute("UPDATE modality_jobs SET state='processing',error=NULL WHERE video_id=%s AND mode=%s", (key, mode))
    state = "ready"
    try:
        if mode == "ocr":
            for ms, image in samples(path, max_edge=1280):
                if stop.is_set():
                    return
                if ms <= job["cursor_ms"]:
                    continue
                evidence = recognize(image)
                with conn.transaction():
                    if evidence:
                        conn.execute("INSERT INTO ocr_frames VALUES (%s,%s,%s)", (key, ms, evidence))
                    checkpoint(ms, ms / duration_ms)
        else:
            rate, seconds = (16000, 30) if mode == "speech" else (48000, 10)
            for ms, audio in windows(path, rate, seconds):
                if stop.is_set():
                    return
                if ms <= job["cursor_ms"]:
                    continue
                end = min(duration_ms, ms + round(len(audio) * 1000 / rate))
                if not audio.any() or end <= ms:
                    with conn.transaction():
                        checkpoint(ms, (0.8 if mode == "speech" else 1) * end / duration_ms)
                    continue
                if mode == "speech":
                    segments = encoder.transcribe(audio)
                    with conn.transaction():
                        for start, finish, text in segments:
                            begin = ms + round(start * 1000)
                            finish_ms = min(end, ms + round(finish * 1000))
                            if begin < finish_ms:
                                conn.execute("""INSERT INTO speech_segments(video_id,timestamp_ms,end_ms,evidence)
                                                VALUES (%s,%s,%s,%s)""", (key, begin, finish_ms, text))
                        checkpoint(ms, 0.8 * end / duration_ms)
                else:
                    embedding = encoder.encode("sound", audio=audio)
                    with conn.transaction():
                        conn.execute("INSERT INTO sound_windows VALUES (%s,%s,%s,%s::vector)",
                                     (key, ms, end, str(embedding)))
                        checkpoint(ms, end / duration_ms)
            if mode == "speech":
                pending = conn.execute("""SELECT timestamp_ms,evidence FROM speech_segments
                                          WHERE video_id=%s AND embedding IS NULL ORDER BY timestamp_ms""",
                                       (key,)).fetchall()
                for i, row in enumerate(pending, 1):
                    if stop.is_set():
                        return
                    vector = encoder.encode("speech", text=row["evidence"])
                    with conn.transaction():
                        conn.execute("UPDATE speech_segments SET embedding=%s::vector WHERE video_id=%s AND timestamp_ms=%s",
                                     (str(vector), key, row["timestamp_ms"]))
                        conn.execute("UPDATE modality_jobs SET progress=%s WHERE video_id=%s AND mode=%s",
                                     (80 + int(19*i/len(pending)), key, mode))
    except NoAudio:
        state = "no_audio"
    conn.execute("UPDATE modality_jobs SET state=%s,progress=100 WHERE video_id=%s AND mode=%s", (state, key, mode))
