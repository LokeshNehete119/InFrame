"""Recover explicit event boundaries before asking the LLM to interpret individual events."""
import re
from dataclasses import dataclass

QUOTES = re.compile(r'''"(?:\\.|[^"\\])*"|“[^”]*”|(?<!\w)'[^']*'(?!\w)''', re.I)
PREFIX = re.compile(r"^(?:find|show me|show|look for)\s+(?:either\s+)?|^either\s+", re.I)
UNORDERED = re.compile(r"(?:\s+in the same video)?\s*,?\s*(?:in (?:either|any) order|regardless of order)\s*[.!?]?$", re.I)
JOIN = re.compile(r"\b(?:followed by|then|before|after|while|and|or)\b", re.I)


@dataclass(frozen=True)
class Pair:
    left: str
    right: str
    op: str
    gap: str = ""


def masked(text):
    return QUOTES.sub(lambda match: "~" * len(match[0]), text)


def pair(text, duration, *, allow_simple):
    visible = masked(text)
    suffix = UNORDERED.search(visible)
    if suffix:
        text, visible = text[:suffix.start()], visible[:suffix.start()]
    # Capture the bounds in the connector, never inside quoted dialogue.
    bounds = list(duration.finditer(visible))
    gap = ""
    if bounds:
        if len(bounds) != 1:
            return None
        bound = bounds[0]
        tokenized = visible[:bound.start()] + "@" + visible[bound.end():]
        match = re.search(r"\b(?:followed\s+within\s+@\s+by|within\s+@\s+(after|before))\b", tokenized, re.I)
        if match:
            start, end = match.start(), match.end()+len(bound[0])-1
            op = (match[1] or "before").upper()
        else:
            if "." not in bound[0]:
                return None
            suffix_bound = re.search(r"\s+within\s+@\s*[.!?]?$", tokenized, re.I)
            if not suffix_bound:
                return None
            first = pair(text[:suffix_bound.start()], duration, allow_simple=True)
            if not first or first.op == "OR":
                return None
            return Pair(first.left, first.right, first.op, text[bound.start():bound.end()])
        gap = text[bound.start():bound.end()]
    else:
        joins = list(JOIN.finditer(visible))
        if len(joins) != 1:
            return None
        match, = joins
        op = {"followed by":"BEFORE","then":"BEFORE","while":"OVERLAPS"}.get(match[0].lower(),match[0].upper())
        if suffix and op != "AND" or not suffix and not allow_simple:
            return None
        start, end = match.span()
    if JOIN.search(visible[:start]) or JOIN.search(visible[end:]) or (suffix and gap):
        return None
    left = text[:start].strip(" ,")
    right = text[end:].strip(" ,").rstrip(".!?").strip()
    if left and right and op != "OR":
        return Pair(left, right, op, gap)
    return None


def explicit_pairs(request, duration):
    text = PREFIX.sub("", request.strip(), count=1)
    visible = masked(text)
    if re.search(r"\b(?:unless|except|without|not|never)\b", visible, re.I):
        return None
    branches = []
    start = 0
    for separator in re.finditer(r"\bor\b", visible, re.I):
        branches.append(text[start:separator.start()].strip(" ,"))
        start = separator.end()
    branches.append(text[start:].strip(" ,"))
    if len(branches) > 4:
        return None
    pairs = [pair(branch, duration, allow_simple=len(branches)>1) for branch in branches]
    return pairs if all(pairs) else None
