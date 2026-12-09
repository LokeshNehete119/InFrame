import av
import pytest
from PIL import Image
from backend.media import inspect_video, samples, InvalidVideo


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "colors.mp4"
    with av.open(str(path), "w") as container:
        stream = container.add_stream("libx264", rate=5)
        stream.width, stream.height = 96, 64
        for color in ["red"] * 10 + ["blue"] * 10:
            frame = av.VideoFrame.from_image(Image.new("RGB", (96, 64), color))
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
    return path


def test_decode(clip):
    assert inspect_video(clip) == pytest.approx(4)
    frames = list(samples(clip))
    assert [t for t, _ in frames] == [0, 2000]
    assert frames[1][1].getpixel((20, 20))[2] > 240


def test_corrupt(tmp_path):
    file = tmp_path / "invalid.mp4"
    file.write_bytes(b"not video")
    with pytest.raises(InvalidVideo):
        inspect_video(file)
