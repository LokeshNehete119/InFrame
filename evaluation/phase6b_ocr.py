"""Phase 6B OCR calibration at 240-line input and frame decoding comparison."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageOps
from backend import ocr
from backend.media import samples
from evaluation.phase6b_prepare import FILM

CAL = Path(".cache/phase6a/calibration/voice.mp4")
LABELS = {
    "cal": {2000:"voice recognition",4000:"voice recognition",8000:None,12000:None,
            44000:"check out",46000:"check out"},
    "fresh": {2000:"keyboard compatibility",4000:"keyboard compatibility",8000:None,10000:None,
              40000:"for tips and information",42000:"for tips and information"},
}


def experiment(split):
    path = CAL if split=="cal" else FILM
    frames = [(ms,im) for ms,im in samples(path,1280) if ms in LABELS[split]]
    results = {}
    for method in ("baseline","upscale","contrast","block"):
        rows = []
        elapsed = 0
        for ms,image in frames:
            image = image.resize((round(image.width*240/image.height),240),Image.Resampling.LANCZOS)
            if method!="baseline":
                image=image.resize((image.width*2,image.height*2),Image.Resampling.LANCZOS)
            if method in ("contrast","block"):
                image=ImageOps.autocontrast(image.convert("L"))
            start=perf_counter()
            words=ocr.recognize(image, 6 if method=="block" else 11)
            elapsed+=perf_counter()-start
            gold=LABELS[split][ms]
            phrases={v for v in LABELS[split].values() if v}
            rows.append(dict(ms=ms, target=gold, recognized=words, correct=gold in words.lower() if gold
                             else not any(p in words.lower() for p in phrases)))
        results[method]=dict(seconds=elapsed,rows=rows)
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("split",choices=LABELS)
    args=parser.parse_args()
    print(json.dumps(experiment(args.split),indent=2))
