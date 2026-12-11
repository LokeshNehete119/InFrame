"""Fetch explicitly licensed/source-published fixtures. Inference never downloads media."""
import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import av
from huggingface_hub import HfFileSystem
from evaluation.prepare_training import REPOSITORY

ASSETS = {
    "sunbird.webm": ("https://upload.wikimedia.org/wikipedia/commons/a/ab/Sunbird_singing_01.webm", "cb6ac4f8e1c54819fa0bd064b5ac353350d3f50251de785a1708cb07f5ce8e21"),
    "voice.mp4": ("https://media.w3.org/wai/perspective-videos/voice-recognition.mp4", "0d4cae740421a92823906ce1064bb8371a5db5eab6873e60267cb86b4b5fff41"),
    "welcome.mp4": ("https://voa-video-ns.akamaized.net/pangeavideo/2021/02/5/5f/5f00c78a-0f84-41e6-949d-bd808bcadf50_240p.mp4", "7821ccc1b6aacbd6530eb2da89e72f63c5f5c19fec052834ff2579fd22f4b8e4"),
    "rooster.wav": ("https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-26806-A-1.wav", "9021db2a8218814e1f90957a179589c7f3167fd1f235f58019890064e23ee5be"),
    "waves.wav": ("https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/1-28135-A-11.wav", "4d04b84d490c4d9ab28a52c4c96d1b14c2f8b132fc4be38166197ae814920742"),
}
# All derivatives use the source clock beginning at zero. In field controls the
# labeled recording occupies [0, 5) seconds exactly once, followed by silence.
SPLITS = {
    "calibration": {"voice.mp4": ("voice.mp4", 53, None), "stairs.mp4": ("KVXJ9.mp4", 14, "rooster.wav"),
                    "entry.mp4": ("VXJS4.mp4", 12, "silent")},
    "heldout": {"lesson.mp4": ("welcome.mp4", 43, None), "table.mp4": ("5NV2Z.mp4", 25, "waves.wav"),
                "cabinet.mp4": ("AKO6M.mp4", 22, "silent")},
}


def clip(source, target, duration, replacement, size=None):
    import numpy as np
    import wave
    with av.open(str(source)) as inp, av.open(str(target), "w") as out:
        track = out.add_stream("libx264", rate=10)
        track.width, track.height = size or (inp.streams.video[0].width, inp.streams.video[0].height)
        track.pix_fmt = "yuv420p"
        audio = None if replacement == "silent" else out.add_stream("aac", rate=44100)
        if audio:
            audio.layout = "mono"
        index = 0
        for frame in inp.decode(video=0):
            if frame.time >= duration:
                break
            if frame.time + 1e-6 < index / 10:
                continue
            frame.pts, frame.time_base = index, Fraction(1, 10)
            out.mux(track.encode(frame))
            index += 1
        out.mux(track.encode())
        if audio and replacement:
            samples = np.zeros((1, index * 4410), dtype=np.int16)
            with wave.open(str(source.parent / replacement), "rb") as wav:
                assert (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) == (44100, 2, 1)
                field = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
                samples[0, :len(field)] = field
            for start in range(0, samples.shape[1], 4096):
                frame = av.AudioFrame.from_ndarray(samples[:, start:start+4096], format="s16", layout="mono")
                frame.sample_rate, frame.pts, frame.time_base = 44100, start, Fraction(1,44100)
                out.mux(audio.encode(frame))
        elif audio:
            with av.open(str(source)) as audio_input:
                for frame in audio_input.decode(audio=0):
                    if frame.time >= duration:
                        break
                    out.mux(audio.encode(frame))
        if audio:
            out.mux(audio.encode())


def main(root):
    root.mkdir(exist_ok=True, parents=True)
    for name, (url, digest) in ASSETS.items():
        path = root / name
        if not path.exists():
            with urlopen(url, timeout=90) as response:
                path.write_bytes(response.read())
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source checksum mismatch: {name}")
    charades = {
        "KVXJ9.mp4": "5e88ee67906e3b6256368997b767798af53720e358c41bb19956ec77cc49c4d8",
        "VXJS4.mp4": "b8cf31da5154899e849dcf00264c103de25826b63f886ec35cde04842f1a6f90",
        "AKO6M.mp4": "188c347e24bbb60403fe6d66770115228ba5e0939df0b59117cb3b5b8fb9e0a9",
        "5NV2Z.mp4": "bdfb25846e65769ff6edbb4f202fe2545ddfbc7f77487311ab8475fe29da0557",
    }
    missing = [name for name in charades if not (root/name).exists()]
    if missing:
        fs = HfFileSystem()
        with fs.open(REPOSITORY+"/videos.zip", "rb", block_size=1024**2) as remote, ZipFile(remote) as archive:
            names = {Path(name).name:name for name in archive.namelist()}
            for name in missing:
                (root/name).write_bytes(archive.read(names[name]))
    for name, digest in charades.items():
        if sha256((root/name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source checksum mismatch: {name}")
    clip(root/"sunbird.webm", root/"sunbird.mp4", 16, None, (640,360))
    for split, files in SPLITS.items():
        folder = root / split
        folder.mkdir(exist_ok=True)
        for name, (src, duration, replacement) in files.items():
            clip(root/src, folder/name, duration, replacement)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
