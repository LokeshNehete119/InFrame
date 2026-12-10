"""CPU-only structured generation through the local Ollama service."""
import json
import re
from collections import Counter
from decimal import Decimal
from typing import Literal
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .temporal import parse
from .clause_plan import explicit_pairs, masked

MODEL = "qwen2.5:3b"
HOST = "http://127.0.0.1:11434"


class ModelUnavailable(RuntimeError):
    pass


class InvalidGeneration(ValueError):
    pass


class Compiled(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(max_length=4000)


def generate(encoder, system, content, schema):
    payload = {
        "model": MODEL, "stream": False, "keep_alive": 0, "format": schema.model_json_schema(),
        "options": {"num_gpu": 0, "num_thread": 4, "num_ctx": 4096,
                    "num_predict": 600, "temperature": 0, "seed": 17},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
    }
    with encoder.external_inference(), httpx.Client(trust_env=False, timeout=180) as client:
        try:
            response = client.post(HOST + "/api/chat", json=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelUnavailable(f"Check the local Ollama server and installed {MODEL} model.") from exc
        try:
            body = response.json()
            if not isinstance(body, dict) or not isinstance(body.get("message"), dict):
                raise InvalidGeneration("Ollama returned an incomplete response. Try a shorter request.")
            if body.get("done_reason") == "length":
                raise InvalidGeneration("Generation exceeded its token budget. Shorten the request.")
            return schema.model_validate_json(body["message"]["content"])
        except (KeyError, ValidationError, json.JSONDecodeError) as exc:
            raise InvalidGeneration("The local model returned an invalid response. Rephrase the request.") from exc


class SourceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["visual", "speech", "phrase", "ocr", "sound", "all"]
    text: str = Field(min_length=1, max_length=500)


class Relation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["BEFORE", "AFTER", "OVERLAPS", "AND", "OR"]
    gap: str = Field(default="", max_length=40)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[SourceEvent] = Field(max_length=32)
    links: list[Relation] = Field(max_length=31)


COMPILER = """Extract an ordered list of events AND the relations between consecutive events from
the request. Copy each event's short search text VERBATIM from the user's words. Use sound for noises,
visual for visible actions, speech for the meaning of dialogue, phrase for quoted dialogue and ocr for
written text on screen. Use BEFORE for followed by, AFTER for after, OVERLAPS for while, AND for
unordered and OR between alternative complete chains. Keep events in the order the user mentions them.
Copy the literal maximum time gap into gap only if supplied, otherwise use an empty string.
If fewer than two events or the request is unsupported, return {"events":[],"links":[]}.
Examples:
A door opens then a siren sounds
{"events":[{"mode":"visual","text":"door opens"},{"mode":"sound","text":"siren"}],"links":[{"op":"BEFORE","gap":""}]}
Find flashing lights within three seconds after hearing a crash
{"events":[{"mode":"visual","text":"flashing lights"},{"mode":"sound","text":"crash"}],"links":[{"op":"AFTER","gap":"three seconds"}]}
Show text SALE while music plays
{"events":[{"mode":"ocr","text":"SALE"},{"mode":"sound","text":"music"}],"links":[{"op":"OVERLAPS","gap":""}]}
<extra_examples>Find a sleeping kitten
{"events":[],"links":[]}"""

MULTI_EVENT_HINT = """For three events return three events and TWO links. For two alternative event pairs return
four events and THREE links (the middle link is OR). "Either order" is one AND link.
Example: glass breaks then a car stops then someone says "ready"
{"events":[{"mode":"sound","text":"glass breaks"},{"mode":"visual","text":"car stops"},{"mode":"phrase","text":"ready"}],"links":[{"op":"BEFORE","gap":""},{"op":"BEFORE","gap":""}]}"""

_SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_NUMBERS = {w: i for i,w in enumerate(_SMALL)}
for i, word in enumerate(_TENS, 2):
    _NUMBERS[word] = i * 10
    for j in range(1, 10):
        _NUMBERS[word + " " + _SMALL[j]] = i * 10 + j
_DURATION = re.compile(r"(?<![\w.])(\d*\.\d{1,3}|\d+|" + "|".join(sorted(_NUMBERS,key=len,reverse=True)) +
                       r")\s*(milliseconds?|ms|seconds?|secs?|s|minutes?|mins?)\b", re.I)

_CONNECTORS = {"then":"BEFORE", "followed by":"BEFORE", "before":"BEFORE", "after":"AFTER",
               "while":"OVERLAPS", "overlaps":"OVERLAPS", "at the same time as":"OVERLAPS"}
_EXACT_SPEECH = re.compile(
    r"\b(?:say|says|saying|said|speak|speaks|speaking|utter|utters|uttering)\s+"
    r"(?:the\s+)?exact\s+(?:words?|phrase)\s*[:'“\"‘]?\s*$", re.I)


def explicit_relation(request, previous, following, suggested):
    # Resolve a single explicit connective between two uniquely located source spans.
    # For coordinated alternatives, repeated spans or nested wording, retain the model's proposal.
    if suggested == "OR" or any(request.count(text) != 1 for text in (previous, following)):
        return suggested
    p, q = request.index(previous), request.index(following)
    between = request[p+len(previous):q] if p < q else request[q+len(following):p]
    words = re.findall(r"\b(?:followed by|at the same time as|before|after|then|while|overlaps)\b", between)
    if len(words) != 1 or re.search(r"\b(?:or|unless|except|never|not)\b", between):
        return suggested
    relation = _CONNECTORS[words[0]]
    if p > q:
        return {"BEFORE":"AFTER", "AFTER":"BEFORE"}.get(relation, relation)
    return relation


def render(plan, request):
    if len(plan.events) < 2 or len(plan.links) != len(plan.events)-1:
        raise InvalidGeneration("Describe at least two events and how they relate.")
    original = masked(request).casefold().replace("-", " ")
    # Alternatives outside quoted evidence must survive interpretation.
    if len(re.findall(r"\bor\b", original)) > sum(link.op=="OR" for link in plan.links):
        raise InvalidGeneration("An alternative was omitted. Rephrase it as two complete sequences.")
    # A generated bound must be attributable to a literal duration in the request.
    durations = Counter(m[0] for m in _DURATION.finditer(original))
    parts = []
    for i, event in enumerate(plan.events):
        if event.text.strip().casefold() not in request.casefold():
            raise InvalidGeneration("Could not ground an interpreted event in your wording. Rephrase or use the builder.")
        if i:
            link = plan.links[i-1]
            parts.append(explicit_relation(request.casefold(), plan.events[i-1].text.casefold(),
                                           event.text.casefold(), link.op))
            if link.gap:
                gap = link.gap.strip().casefold().replace("-", " ")
                match = _DURATION.fullmatch(gap)
                if not match or not durations[gap] or link.op == "OR":
                    raise InvalidGeneration("Could not verify the interpreted time bound.")
                durations[gap] -= 1
                number, unit = match.groups()
                seconds = Decimal(_NUMBERS[number]) if number in _NUMBERS else Decimal(number)
                if unit.startswith(("ms","milli")):
                    seconds /= 1000
                elif unit.startswith("min"):
                    seconds *= 60
                if seconds != round(seconds,3):
                    raise InvalidGeneration("The smallest supported time unit is one millisecond.")
                parts.append("WITHIN " + f"{seconds:.3f}".rstrip("0").rstrip(".") + " SECONDS")
        text = event.text.strip()
        mode = event.mode
        start = request.casefold().find(text.casefold())
        if request.casefold().count(text.casefold()) == 1 and _EXACT_SPEECH.search(request[:start]):
            mode = "phrase"
        parts.append(mode + ":" + json.dumps(text, ensure_ascii=False))
    if any(durations.values()):
        raise InvalidGeneration("A duration in your request was not represented. Review it in the builder.")
    query = " ".join(parts)
    try:
        parse(query)
    except ValueError as exc:
        raise InvalidGeneration(f"Invalid interpreted sequence. {exc}") from exc
    return Compiled(query=query)


def compile_query(encoder, request):
    pairs = explicit_pairs(request, _DURATION)
    if pairs:
        events, links = [], []
        for pair in pairs:
            if events:
                links.append(Relation(op="OR"))
            events.extend(clause_event(encoder, clause) for clause in (pair.left, pair.right))
            links.append(Relation(op=pair.op, gap=pair.gap))
        return render(Plan(events=events, links=links), request)
    # Extra examples help longer chains, but reduced precision on simple pairs in the pilot.
    connectors = re.findall(r"\b(?:then|followed by|before|after|while|and|or)\b", request, re.I)
    complex_chain = len(connectors) > 1 or re.search(r"\beither\b", request, re.I)
    prompt = COMPILER.replace("<extra_examples>", MULTI_EVENT_HINT + "\n" if complex_chain else "")
    return render(generate(encoder, prompt, request, Plan), request)


class EventMode(BaseModel):
    mode: Literal["visual", "speech", "phrase", "ocr", "sound", "all"]


def clause_event(encoder, clause):
    cues = (
        ("phrase", r"(?:someone\s+)?(?:says?|saying|speaks?|speaking)\s+(?:the\s+)?exact\s+(?:words?|phrase)\s+"),
        ("ocr", r"(?:the\s+)?(?:on[- ]screen|written)\s+(?:text|words?|title)\s+"),
        ("sound", r"(?:the\s+)?sound\s+of\s+|(?:hearing|hear)\s+"),
        ("visual", r"(?:a\s+|an\s+)?visible\s+|(?:seeing|see)\s+"),
    )
    for mode, cue in cues:
        match = re.match(cue, clause, re.I)
        if match:
            text = clause[match.end():].strip()
            if len(text) > 1 and (text[0],text[-1]) in [('"','"'),("'","'"),("“","”")]:
                text = text[1:-1]
            if not text.strip():
                raise InvalidGeneration("An event description is empty.")
            return SourceEvent(mode=mode, text=text)
    # Only the modality is generated. The event wording remains attributable to this clause.
    choice = generate(encoder, """Classify the user's event for video search.
Return JSON with one field, mode. Actions specifically about what you hear, including
crowd reactions and the absence of noise, belong to the audio index.
Examples:
applause -> {"mode":"sound"}
a room goes quiet -> {"mode":"sound"}
a person waves -> {"mode":"visual"}
a bird on a branch -> {"mode":"visual"}
a speech about gardening -> {"mode":"speech"}
a board reads OPEN -> {"mode":"ocr"}
a kettle whistles -> {"mode":"sound"}
Use all if there is no clear sensory modality.""", clause, EventMode)
    return SourceEvent(mode=choice.mode, text=clause)
