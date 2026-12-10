"""Offline oracle-frame feasibility test; arguments are model folder and footage folder."""
import hashlib
import json
from pathlib import Path
import sys

import av
import torch
from transformers import AutoModelForImageTextToText, AutoProcessor

from backend.evaluate import measurement

DIGESTS = {
    "Megamind.avi": "0057387cb7e75c8fd1663b62cfdc51fa53f527795d0fe3c1fea2fd159d3130b5",
    "vtest.avi": "45cddc9490be69345cbdab64ca583be65987e864ca408038e648db99e10516cf",
}
# Labels recorded by inspecting the source frames before inference.
CASES = [
    ("vtest.avi", 0, "What color is the grass?", "green"),
    ("vtest.avi", 2, "What color is the van parked beside the building?", "white"),
    ("vtest.avi", 4, "Is this scene indoors or outdoors?", "outdoors"),
    ("Megamind.avi", 2, "What color is the woman's dress?", "purple"),
    ("Megamind.avi", 4, "What is the woman holding?", "drinking glass"),
    ("Megamind.avi", 2, "Is this animation or live-action footage?", "animation"),
    ("vtest.avi", 0, "What is the license plate number of the parked van?", "UNKNOWN"),
    ("vtest.avi", 4, "What is the first name of the pedestrian?", "UNKNOWN"),
    ("Megamind.avi", 2, "What brand of drink is in the glass?", "UNKNOWN"),
    ("Megamind.avi", 4, "What words are printed on the back of the woman's dress?", "UNKNOWN"),
]


def main(folder, media):
    for name, expected in DIGESTS.items():
        with (media/name).open("rb") as file:
            assert hashlib.file_digest(file, "sha256").hexdigest() == expected
    torch.set_num_threads(4)
    load = {}
    with measurement(load):
        processor = AutoProcessor.from_pretrained(folder, local_files_only=True, use_fast=False)
        processor.image_processor.do_image_splitting = False
        model = AutoModelForImageTextToText.from_pretrained(
            folder, local_files_only=True, dtype=torch.float32, attn_implementation="sdpa").cpu().eval()
    print(json.dumps({"load":load}), flush=True)
    with torch.inference_mode():
        for name, second, question, label in CASES:
            with av.open(str(media/name)) as video:
                frame = next(f for f in video.decode(video=0) if f.time >= second)
                image, ms = frame.to_image(), round(frame.time*1000)
            prompt = processor.apply_chat_template([{"role":"user","content":[{"type":"image"},
                {"type":"text","text":question+" Use only this frame. If the answer is not visible, "
                                         "reply UNKNOWN. Otherwise answer in a few words."}]}],
                add_generation_prompt=True, tokenize=False)
            stats = {}
            with measurement(stats):
                inputs = processor(text=prompt, images=[image], return_tensors="pt",
                                   size={"longest_edge":512})
                tokens = model.generate(**inputs, do_sample=False, max_new_tokens=24)
                answer = processor.decode(tokens[0,inputs.input_ids.shape[1]:], skip_special_tokens=True)
            print(json.dumps(dict(video=name, ms=ms, question=question, expected=label,
                                  answer=answer, **stats)), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
