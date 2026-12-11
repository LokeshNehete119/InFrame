"""Freeze source IDs and acquire Phase 6B-only validation footage."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
from zipfile import ZipFile
from huggingface_hub import HfFileSystem
from evaluation.prepare_training import REPOSITORY

ROOT = Path(".cache/phase6b")
FILM = ROOT/"keyboard.mp4"
STA = ROOT/"E6DLK.mp4"
if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    if not FILM.exists():
        with urlopen("https://media.w3.org/wai/perspective-videos/keyboard-compatibility.mp4") as response:
            FILM.write_bytes(response.read())
    assert sha256(FILM.read_bytes()).hexdigest() == "048364d5fcf24660ac2e18674e326af3b7d266ebbaa8cc07ac113ce652ab515d"
    if not STA.exists():
        with HfFileSystem().open(REPOSITORY+"/videos.zip","rb",block_size=1024**2) as remote, ZipFile(remote) as archive:
            entry, = [item for item in archive.namelist() if Path(item).name==STA.name]
            STA.write_bytes(archive.read(entry))
    assert sha256(STA.read_bytes()).hexdigest() == "e2b6931af3e6a759879ea82adc3ec7dc617164a6002ff25ac1cf46e1a545d539"
