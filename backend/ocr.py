import io
import os
from pathlib import Path
import shutil
import subprocess


def recognize(image, psm=11):
    binary = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not binary:
        binary = str(Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR" / "tesseract.exe")
    data = io.BytesIO()
    image.save(data, "PNG")
    result = subprocess.run([binary, "stdin", "stdout", "-l", "eng", "--psm", str(psm)],
                            input=data.getvalue(), capture_output=True, timeout=45,
                            env={**os.environ, "OMP_THREAD_LIMIT": "2"})
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf8", "replace")[-400:])
    return " ".join(result.stdout.decode("utf8").split())


def load_rapid():
    from rapidocr_onnxruntime import RapidOCR
    detector = os.getenv("INFRAME_OCR_DETECTOR")
    options = {"det_model_path": detector} if detector else {}
    return RapidOCR(intra_op_num_threads=4, inter_op_num_threads=1, **options)


def rapid_text(model, image):
    result, _ = model(image, use_cls=False)
    return " ".join(row[1] for row in result or [])
