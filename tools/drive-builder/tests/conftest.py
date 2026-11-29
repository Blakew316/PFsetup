import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def make_video(tmp_path):
    """Create a short real video so conversion runs through actual ffmpeg."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")

    def _make(name="clip.mkv", codec="mpeg4", seconds=3, height=240):
        path = tmp_path / name
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc=size={height*16//9}x{height}:rate=15:duration={seconds}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
            "-c:v", codec, "-c:a", "mp3" if codec != "libx264" else "aac", "-shortest", str(path),
        ], check=True)
        return path

    return _make
