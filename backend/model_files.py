from .config import ROOT, REVISION

# The revision directory is also the identity of each local checkpoint.
FILES = {
    "visual": ("openai/clip-vit-base-patch32", REVISION, ["*.json", "merges.txt", "pytorch_model.bin"]),
    "whisper": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
                ["*.json", "model.bin", "vocabulary.txt"]),
    "speech": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
               ["*.json", "model.safetensors", "vocab.txt"]),
    "sound": ("laion/clap-htsat-unfused", "8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a",
              ["*.json", "merges.txt", "pytorch_model.bin"]),
}


def path(kind):
    return ROOT / "models" / FILES[kind][1]
