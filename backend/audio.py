"""Decode the first audio track through FFmpeg into bounded mono float32 windows."""
import av
import numpy as np
from .media import MAX_SECONDS


class NoAudio(Exception):
    pass


def windows(path, rate, seconds):
    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise NoAudio()
        stream = container.streams.audio[0]
        origin = (container.start_time or 0) / av.time_base
        resample = av.AudioResampler(format="flt", layout="mono", rate=rate)
        buffer = np.empty(rate * seconds, dtype=np.float32)
        filled = 0
        position = None

        def decoded():
            for frame in container.decode(stream):
                yield from resample.resample(frame)
            yield from resample.resample(None)

        for frame in decoded():
            values = frame.to_ndarray().ravel()
            timestamp = round((frame.time - origin) * rate) if frame.time is not None else position
            if timestamp is None:
                timestamp = 0
            if timestamp > MAX_SECONDS * rate:
                raise ValueError("Audio exceeds the duration limit.")
            if position is None:
                position = max(0, timestamp)
            # End a window at timeline gaps instead of collapsing time across the gap.
            if timestamp > position + 2:
                if filled:
                    yield round((position-filled)*1000/rate), buffer[:filled].copy()
                filled = 0
                position = timestamp
            values = values[max(0, position - timestamp):]
            while values.size:
                n = min(values.size, len(buffer) - filled)
                buffer[filled:filled+n] = values[:n]
                filled += n
                position += n
                values = values[n:]
                if filled == len(buffer):
                    yield round((position-filled)*1000/rate), buffer.copy()
                    filled = 0
        if filled:
            yield round((position-filled)*1000/rate), buffer[:filled].copy()
        if position is None:
            raise NoAudio()
