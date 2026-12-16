"""CPU-only structured generation through the local Ollama service."""
from time import perf_counter
from .qa_trace import active
import json
import httpx
from pydantic import ValidationError


MODEL = "qwen2.5:3b"
HOST = "http://127.0.0.1:11434"


class ModelUnavailable(RuntimeError):
    pass


class InvalidGeneration(ValueError):
    pass


def generate(encoder, system, content, schema):
    payload = {
        "model": MODEL, "stream": False, "keep_alive": 0, "format": schema.model_json_schema(),
        "options": {"num_gpu": 0, "num_thread": 4, "num_ctx": 4096,
                    "num_predict": 600, "temperature": 0, "seed": 17},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
    }
    trace = active.get()
    call = {"schema": schema.__name__, "messages": payload["messages"]}
    start = perf_counter()
    with encoder.external_inference(), httpx.Client(trust_env=False, timeout=180) as client:
        try:
            response = client.post(HOST + "/api/chat", json=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelUnavailable(f"Check the local Ollama server and installed {MODEL} model.") from exc
        finally:
            if trace is not None:
                elapsed = round((perf_counter() - start)*1000)
                trace["verification_ms" if schema.__name__ == "Support" else "generation_ms"] += elapsed
                call["elapsed_ms"] = elapsed
                trace["calls"].append(call)
        try:
            body = response.json()
            if trace is not None:
                call["response"] = body
            if not isinstance(body, dict) or not isinstance(body.get("message"), dict):
                raise InvalidGeneration("Ollama returned an incomplete response. Try a shorter request.")
            if body.get("done_reason") == "length":
                raise InvalidGeneration("Generation exceeded its token budget. Shorten the request.")
            return schema.model_validate_json(body["message"]["content"])
        except (KeyError, ValidationError, json.JSONDecodeError) as exc:
            raise InvalidGeneration("The local model returned an invalid response. Rephrase the request.") from exc
