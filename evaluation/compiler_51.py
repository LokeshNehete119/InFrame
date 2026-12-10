"""Six first-use compiler probes. Print predictions and check the complete typed chains."""
from time import perf_counter

from fastapi.testclient import TestClient

from backend.api import app
from backend.temporal import parse

CASES = [
    ("Show me hearing thunder and seeing lightning, regardless of order.",
     'sound:"thunder" AND visual:"lightning"'),
    ("Find a kettle whistling and the on-screen word TEA in any order.",
     'sound:"a kettle whistling" AND ocr:"TEA"'),
    ('Find either the written text CLOSED before hearing footsteps, or seeing a curtain while hearing a violin.',
     'ocr:"CLOSED" BEFORE sound:"footsteps" OR visual:"a curtain" OVERLAPS sound:"a violin"'),
    ('Show the on-screen text "up or down" then hearing a chime or the written word EAST followed by seeing a compass.',
     'ocr:"up or down" BEFORE sound:"a chime" OR ocr:"EAST" BEFORE visual:"a compass"'),
    ('Find hearing a shutter followed within 0.375 seconds by seeing a flash.',
     'sound:"a shutter" BEFORE WITHIN 0.375 SECONDS visual:"a flash"'),
    ('Show seeing a scoreboard within 0.25 seconds after hearing a buzzer.',
     'visual:"a scoreboard" AFTER WITHIN 0.25 SECONDS sound:"a buzzer"'),
]


if __name__ == "__main__":
    client = TestClient(app)
    correct = 0
    for query, expected in CASES:
        start = perf_counter()
        response = client.post("/sequence/compile", json={"query":query})
        result = response.json()
        success = response.is_success and parse(result["query"]) == parse(expected)
        correct += success
        print(query, result, success, round(perf_counter()-start,3), flush=True)
    print(f"Complete AST matches: {correct}/{len(CASES)}")
