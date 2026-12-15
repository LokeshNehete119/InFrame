"""Phase 2 isolated OCR trial. Frame directories and recognized text are private cache artifacts."""
from hashlib import file_digest
import json
import os
import time
from pathlib import Path


MODELS = {
    "PP-OCRv5_mobile_det": "0d63e78e2b680928f6b1747d76a08db6e645efb7",
    "en_PP-OCRv5_mobile_rec": "267c36e24c331595590fe7bd72bde2436fd286f2",
}
MODEL_DIR = Path(__file__).resolve().parents[1] / ".cache/paddle-models/official_models"


def fetch_models():
    from huggingface_hub import snapshot_download

    for name, revision in MODELS.items():
        snapshot_download(f"PaddlePaddle/{name}", revision=revision,
                          local_dir=MODEL_DIR / name, allow_patterns=["inference.*", "config.json"])


def prepare(path, output):
    import av

    output.mkdir(parents=True, exist_ok=False)
    groups = {"periodic": [], "hybrid": [], "dense": []}
    start = time.perf_counter()
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        graph = av.filter.Graph()
        source = graph.add_buffer(template=stream)
        # Adapted from MomentSearch _sample_scene at 875b55f (Apache-2.0).
        select = graph.add("select", "gt(scene,0.3)")
        sink = graph.add("buffersink")
        source.link_to(select)
        select.link_to(sink)
        graph.configure()
        periodic = dense = 0
        for frame in container.decode(stream):
            if frame.time is None:
                continue
            ms = max(0, round((frame.time - (container.start_time or 0) / av.time_base) * 1000))
            source.push(frame)
            try:
                sink.pull()
                cut = True
            except av.error.BlockingIOError:
                cut = False
            selected = ms >= dense or cut
            if ms >= periodic:
                groups["periodic"].append(ms)
            if ms >= periodic or cut:
                groups["hybrid"].append(ms)
            if ms >= dense:
                groups["dense"].append(ms)
            if selected:
                im = frame.to_image()
                im.thumbnail((1280, 1280))
                im.save(output/f"{ms}.png")
            periodic = (ms // 2000 + 1) * 2000
            dense = (ms // 250 + 1) * 250
    counts = {k: len(v) for k, v in groups.items()}
    with path.open("rb") as original:
        groups["source_sha256"] = file_digest(original, "sha256").hexdigest()
    (output / "groups.json").write_text(json.dumps(groups))
    print(output, counts, time.perf_counter()-start)


def recognize(engine, directories):
    import psutil
    import threading

    process = psutil.Process()
    peak = 0
    done = threading.Event()

    def monitor():
        nonlocal peak
        while not done.wait(0.05):
            try:
                processes = [process, *process.children(recursive=True)]
                peak = max(peak, sum(p.memory_info().rss for p in processes if p.is_running()))
            except psutil.Error:
                continue

    threading.Thread(target=monitor, daemon=True).start()
    if engine == "paddle":
        for name in MODELS:
            if not (MODEL_DIR / name / "inference.pdiparams").is_file():
                raise FileNotFoundError("Run the explicit fetch-models step first.")
        os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
        from paddleocr import PaddleOCR

        model = PaddleOCR(
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_recognition_model_name="en_PP-OCRv5_mobile_rec",
            text_detection_model_dir=str(MODEL_DIR / "PP-OCRv5_mobile_det"),
            text_recognition_model_dir=str(MODEL_DIR / "en_PP-OCRv5_mobile_rec"),
            device="cpu",
            cpu_threads=4,
            enable_mkldnn=False,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
    else:
        from backend.ocr import recognize as tesseract
        from PIL import Image

    try:
        for folder in directories:
            output = folder / f"{engine}.jsonl"
            temporary = output.with_suffix(".partial")
            frames = sorted(folder.glob("*.png"), key=lambda file: int(file.stem))
            with temporary.open("w", encoding="utf8") as stream:
                for frame in frames:
                    start = time.perf_counter()
                    if engine == "paddle":
                        result = next(iter(model.predict(str(frame))))
                        text = " ".join(result["rec_texts"])
                    else:
                        with Image.open(frame) as image:
                            text = tesseract(image)
                    row = [int(frame.stem), text, time.perf_counter() - start, peak]
                    print(json.dumps(row), file=stream, flush=True)
            temporary.replace(output)
    finally:
        done.set()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-models")
    sample = commands.add_parser("prepare")
    sample.add_argument("source", type=Path)
    sample.add_argument("output", type=Path)
    for engine in ("tess", "paddle"):
        commands.add_parser(engine).add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source, args.output)
    elif args.command == "fetch-models":
        fetch_models()
    else:
        recognize(args.command, args.directories)
