import re
from .db import connect
from .fusion import fuse, weights_for

# Only these internal identifiers/expressions are interpolated. User text is always a parameter.
SOURCES = {
    "visual": ("frames", "NULL::text", "NULL::integer"),
    "speech": ("speech_segments", "f.evidence", "f.end_ms"),
    "sound": ("sound_windows", "'Audio excerpt'::text", "f.end_ms"),
    "ocr": ("ocr_frames", "f.evidence", "NULL::integer"),
}


def search(encoder, query, limit, mode="visual", exact=False, video_ids=None, whole_phrase=False):
    table, evidence, end = SOURCES[mode]
    params = {"mode": mode, "limit": limit, "query": query}
    if mode == "ocr" or (mode == "speech" and exact):
        score = "NULL::float"
        predicate = "strpos(lower(f.evidence), lower(%(query)s)) > 0"
        if mode == "ocr" and " " in query:
            # OCR can collapse a word gap in title text (e.g. VideoCaptions).
            # Preserve literal matches and the original evidence used for playback.
            spaced = r"regexp_replace(f.evidence, '([a-z])([A-Z])', '\1 \2', 'g')"
            predicate = f"({predicate} OR strpos(lower({spaced}), lower(%(query)s)) > 0)"
        if whole_phrase:
            literal = re.sub(r'([\\.^$|?*+(){}\[\]])', r'\\\1', query)
            left = r"\m" if re.match(r"\w", query[0]) else ""
            right = r"\M" if re.match(r"\w", query[-1]) else ""
            params["phrase"] = left + literal + right
            predicate = "f.evidence ~* %(phrase)s"
        order = "v.id, f.timestamp_ms"
    else:
        distance = "(f.embedding <=> %(vector)s::vector)"
        score = "1 - " + distance
        predicate = "f.embedding IS NOT NULL"
        order = distance + ", v.id, f.timestamp_ms"
    ready = "v.status='ready'" if mode == "visual" else """
        EXISTS (SELECT 1 FROM modality_jobs j WHERE j.video_id=v.id AND j.mode=%(mode)s AND j.state='ready')"""
    if video_ids is not None:
        params["videos"] = video_ids
        predicate += " AND f.video_id = ANY(%(videos)s::uuid[])"
    with connect() as conn:
        if mode != "ocr" and not (mode == "speech" and exact):
            available = conn.execute(f"""SELECT 1 FROM {table} f JOIN videos v ON v.id=f.video_id
                                         WHERE {ready} AND {predicate} LIMIT 1""", params).fetchone()
            if not available:
                return []
            params["vector"] = str(encoder.query_vector(mode, query))
        return conn.execute(f"""
            SELECT hits.*, (SELECT t.timestamp_ms FROM frames t WHERE t.video_id=hits.video_id
                            ORDER BY abs(t.timestamp_ms-hits.timestamp_ms), t.timestamp_ms LIMIT 1) AS thumbnail_ms
            FROM (SELECT f.video_id, v.name, f.timestamp_ms, {end} AS end_ms, {evidence} AS evidence,
                         %(mode)s::text AS modality, {score} AS score
                  FROM {table} f JOIN videos v ON v.id=f.video_id
                  WHERE {ready} AND {predicate} ORDER BY {order} LIMIT %(limit)s) hits
            ORDER BY hits.score DESC NULLS LAST, hits.video_id, hits.timestamp_ms
        """, params).fetchall()


def candidates(encoder, query, depth, weights, video_ids=None):
    modes = [mode for mode, weight in weights.items() if weight]
    resident = getattr(encoder, "kind", None)
    order = sorted(modes, key=lambda mode: mode != resident)
    results = {mode: search(encoder, query, depth, mode, video_ids=video_ids) for mode in order}
    return {mode: results[mode] for mode in modes}


def universal(encoder, query, limit, overrides=None, ranker=None):
    weights = weights_for(overrides)
    lists = candidates(encoder, query, max(50, limit*3), weights)
    hits = fuse(lists, weights)
    if ranker:
        hits = ranker.sort(hits)
    return hits[:limit]
