"""Downloading and converting demo videos.

Every video on the drive ends up as H.264 + AAC in an MP4 at no more than 1080p,
with the index at the front (faststart). That is the one combination every
Google TV / Android TV box decodes in hardware, and it starts instantly from a
USB drive. Anything else gets re-encoded here, once, on the merchant's computer
instead of failing on the TV.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]

MAX_HEIGHT = 1080
TV_SAFE_VIDEO = {"h264"}
TV_SAFE_AUDIO = {"aac", "mp3"}


class MediaError(RuntimeError):
    """A video could not be fetched or converted; the message is shown to the merchant."""


def default_runner(args: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(list(args), capture_output=True, text=True, check=False)


def yt_dlp_command() -> list[str]:
    """Prefer the yt-dlp installed with this tool so the version is predictable."""
    if importlib.util.find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    raise MediaError("yt-dlp is not installed (run: pip install yt-dlp)")


def require_ffmpeg() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        raise MediaError(
            f"{' and '.join(missing)} not found. Install ffmpeg (https://ffmpeg.org/download.html) and try again."
        )


def source_fingerprint(source: str, start: float | None, end: float | None) -> str:
    """Stable ID for "this source with this trim" so re-runs can skip finished work."""
    payload = json.dumps([source.strip(), start, end])
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


@dataclass
class Probe:
    video_codec: str | None
    audio_codec: str | None
    width: int
    height: int
    duration: float
    container: str

    @property
    def tv_safe(self) -> bool:
        return (
            self.video_codec in TV_SAFE_VIDEO
            and (self.audio_codec is None or self.audio_codec in TV_SAFE_AUDIO)
            and self.height <= MAX_HEIGHT
            and "mp4" in self.container
        )


def probe(path: Path, run: Runner = default_runner) -> Probe:
    result = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(path),
    ])
    if result.returncode != 0:
        raise MediaError(f"not a readable video ({result.stderr.strip()[:200]})")
    info = json.loads(result.stdout or "{}")
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise MediaError("file has no video track")
    fmt = info.get("format", {})
    return Probe(
        video_codec=video.get("codec_name"),
        audio_codec=audio.get("codec_name") if audio else None,
        width=int(video.get("width") or 0),
        height=int(video.get("height") or 0),
        duration=float(fmt.get("duration") or video.get("duration") or 0.0),
        container=str(fmt.get("format_name", "")),
    )


def download(url: str, cache_dir: Path, fingerprint: str, run: Runner = default_runner) -> Path:
    """Download ``url`` into the cache once; later runs reuse the cached file."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    existing = _cached(cache_dir, fingerprint)
    if existing:
        return existing
    template = str(cache_dir / f"{fingerprint}.%(ext)s")
    result = run(yt_dlp_command() + [
        "--no-playlist",            # links copied from a playlist must fetch one video
        "--no-progress",
        "--no-warnings",
        "--retries", "5",
        "--fragment-retries", "5",
        "-f", f"bv*[height<={MAX_HEIGHT}]+ba/b[height<={MAX_HEIGHT}]/bv*+ba/b",
        "-S", f"vcodec:h264,res:{MAX_HEIGHT},acodec:m4a",
        "--merge-output-format", "mp4",
        "-o", template,
        url,
    ])
    found = _cached(cache_dir, fingerprint)
    if result.returncode != 0 or not found:
        raise MediaError(_explain_download_error(result.stderr or result.stdout or ""))
    return found


def _cached(cache_dir: Path, fingerprint: str) -> Path | None:
    for candidate in sorted(cache_dir.glob(f"{fingerprint}.*")):
        if candidate.suffix not in (".part", ".ytdl", ".temp") and ".part" not in candidate.name:
            return candidate
    return None


def _explain_download_error(stderr: str) -> str:
    text = stderr.strip()
    lowered = text.lower()
    hints = [
        ("private video", "the video is private"),
        ("video unavailable", "the video was removed or is unavailable"),
        ("sign in to confirm your age", "YouTube requires sign-in for this video (age-restricted)"),
        ("sign in to confirm you", "YouTube is asking to confirm you're not a bot; wait a while or use --cookies-from-browser"),
        ("unsupported url", "that link is not a video page yt-dlp understands"),
        ("http error 404", "the link is broken (404)"),
        ("unable to download webpage", "couldn't reach the site; check the internet connection"),
    ]
    for needle, message in hints:
        if needle in lowered:
            return message
    last_line = text.splitlines()[-1] if text else "unknown error"
    return f"download failed: {last_line[:240]}"


def make_tv_safe(
    source: Path,
    destination: Path,
    start: float | None = None,
    end: float | None = None,
    run: Runner = default_runner,
) -> Probe:
    """Write ``destination`` as a TV-safe MP4, trimming if asked. Returns the final probe."""
    info = probe(source, run)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part.mp4")
    trim = start is not None or end is not None

    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if start is not None:
        args += ["-ss", f"{start:.3f}"]
    args += ["-i", str(source)]
    if end is not None:
        # -t is relative to the (already seeked) start.
        args += ["-t", f"{end - (start or 0.0):.3f}"]
    args += ["-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn"]

    if info.tv_safe and not trim:
        args += ["-c", "copy"]
    else:
        args += [
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p",
            "-vf", f"scale=-2:'min({MAX_HEIGHT},ih)'",
            "-c:a", "aac", "-b:a", "160k", "-ac", "2",
        ]
    args += ["-movflags", "+faststart", "-f", "mp4", str(partial)]

    result = run(args)
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        raise MediaError(f"converting the video failed: {(result.stderr or '').strip()[-240:]}")
    partial.replace(destination)
    return probe(destination, run)
