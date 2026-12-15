"""One resident neural model across the worker and all request threads."""
import gc
from contextlib import contextmanager
from functools import lru_cache
from threading import Lock

import torch
from .model_files import path


class Encoder:
    def __init__(self):
        self.lock = Lock()
        self.kind = self.model = self.processor = None
        torch.set_num_threads(4)
        self.query_vector = lru_cache(maxsize=128)(self._query_vector)

    def _query_vector(self, kind, text):
        return self.encode(kind, text=text)

    @contextmanager
    def external_inference(self):
        """Reserve the worker's model slot for a transient local generator."""
        with self.lock:
            self.model = self.processor = self.kind = None
            gc.collect()
            yield

    def _load(self, kind):
        if self.kind == kind:
            return
        self.model = self.processor = self.kind = None
        gc.collect()
        if kind == "ocr":
            from .ocr import load_rapid
            self.model = load_rapid()
            self.kind = kind
            return
        folder = str(path(kind))
        if kind == "whisper":
            from faster_whisper import WhisperModel
            self.model = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=4,
                                      local_files_only=True)
        elif kind == "speech":
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(folder, device="cpu", local_files_only=True)
        else:
            from transformers import CLIPModel, CLIPProcessor, ClapModel, ClapProcessor
            model, processor = (CLIPModel, CLIPProcessor) if kind == "visual" else (ClapModel, ClapProcessor)
            self.processor = processor.from_pretrained(folder, local_files_only=True, use_fast=False)
            self.model = model.from_pretrained(folder, local_files_only=True).cpu().eval()
        self.kind = kind

    def read_text(self, image):
        from .ocr import rapid_text
        with self.lock:
            self._load("ocr")
            return rapid_text(self.model, image)

    def transcribe(self, audio):
        with self.lock:
            self._load("whisper")
            segments, _ = self.model.transcribe(audio, beam_size=1, vad_filter=True,
                                                condition_on_previous_text=False)
            return [(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]

    @torch.inference_mode()
    def encode(self, kind="visual", **inputs):
        with self.lock:
            self._load(kind)
            if kind == "speech":
                return self.model.encode(inputs["text"], normalize_embeddings=True,
                                         show_progress_bar=False).tolist()
            if "text" in inputs:
                tokens = self.processor(text=inputs["text"], return_tensors="pt", truncation=True,
                                        max_length=77 if kind == "visual" else 512)
                features = self.model.get_text_features(**tokens)
            elif kind == "sound":
                audio = self.processor(audio=inputs["audio"], sampling_rate=48000, return_tensors="pt")
                features = self.model.get_audio_features(**audio)
            else:
                pixels = self.processor(images=inputs["image"], return_tensors="pt")
                features = self.model.get_image_features(**pixels)
            return torch.nn.functional.normalize(features.float(), dim=-1)[0].tolist()
