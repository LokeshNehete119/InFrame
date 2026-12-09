"""Prepare the small Phase 3 reference corpus after the README's Phase 2 fixtures."""
import argparse
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

from huggingface_hub import HfFileSystem


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fixtures", type=Path, help="Directory with wai-captions.mp4, dog.wav and rain.wav")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    from test_real_media import sound_fixture

    film = args.fixtures / "wai-captions.mp4"
    target = args.output / film.name
    if film.resolve() != target.resolve():
        shutil.copyfile(film, target)
    sound_fixture(film, args.fixtures / "dog.wav", args.fixtures / "rain.wav", args.output / "field-audio.mp4")

    archive = ("datasets/jwnt4/charades-sta-test@64f4545c5c6d15e0983ca50d7af0ec3282b79e33/videos.zip")
    with HfFileSystem().open(archive, "rb", block_size=1024**2) as remote, ZipFile(remote) as zipped:
        paths = {Path(name).name: name for name in zipped.namelist()}
        for filename in ("3MSZA.mp4", "YVKIV.mp4", "AMT7R.mp4"):
            (args.output / filename).write_bytes(zipped.read(paths[filename]))


if __name__ == "__main__":
    main()
