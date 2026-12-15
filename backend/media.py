from pathlib import Path

import av

MAX_BYTES = 512 * 1024**2
MAX_SECONDS = 3600
INTERVAL_MS = 2000


class InvalidVideo(ValueError):
    pass


def inspect_stream(container):
    if not container.streams.video:
        raise InvalidVideo("The file has no video track.")
    stream = container.streams.video[0]
    if stream.codec_context.name != "h264" or "mp4" not in container.format.name.split(","):
        raise InvalidVideo("Choose an H.264 MP4 video.")
    if not 0 < stream.width * stream.height <= 3840 * 2160:
        raise InvalidVideo("Video exceeds the 4K frame limit.")
    if not container.duration or not 0 < container.duration <= MAX_SECONDS * av.time_base:
        raise InvalidVideo("Video must have a known duration of up to one hour.")
    return stream


def inspect_video(path: Path) -> float:
    try:
        with av.open(str(path)) as container:
            stream = inspect_stream(container)
            if next(container.decode(stream), None) is None:
                raise InvalidVideo("Video contains no decodable frames.")
            return container.duration / av.time_base
    except av.FFmpegError as exc:
        raise InvalidVideo("Could not decode this video.") from exc


def samples(path: Path, max_edge=640, interval_ms=INTERVAL_MS):
    with av.open(str(path)) as container:
        stream = inspect_stream(container)
        origin = container.start_time / av.time_base if container.start_time is not None else 0
        target = 0
        for frame in container.decode(stream):
            if frame.time is None:
                continue
            timestamp = max(0, round((frame.time - origin) * 1000))
            if timestamp > MAX_SECONDS * 1000 or frame.width * frame.height > 3840 * 2160:
                raise InvalidVideo("Decoded video exceeds indexing limits.")
            if timestamp >= target:
                image = frame.to_image()
                image.thumbnail((max_edge, max_edge))
                yield timestamp, image
                target = (timestamp // interval_ms + 1) * interval_ms
