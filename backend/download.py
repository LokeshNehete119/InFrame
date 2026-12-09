from huggingface_hub import snapshot_download
import sys
from .model_files import FILES, path

if __name__ == "__main__":
    for kind in sys.argv[1:] or FILES:
        repo, revision, patterns = FILES[kind]
        snapshot_download(repo, revision=revision, allow_patterns=patterns, local_dir=str(path(kind)))
