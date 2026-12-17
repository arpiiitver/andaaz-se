"""Video helpers built on the ffmpeg binary bundled with imageio-ffmpeg (works on Windows and Lambda)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def _run(args: list[str], *, binary_out: bool = False) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        **({} if binary_out else {"text": True, "encoding": "utf-8", "errors": "replace"}),
    )
    if proc.returncode != 0:
        err = proc.stderr if isinstance(proc.stderr, str) else proc.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"ffmpeg failed: {err.strip()[-800:]}")
    return proc


def probe_duration(src: str) -> float:
    """Duration in seconds. `src` is a local path or an http(s) URL."""
    proc = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", src],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        raise RuntimeError(f"Could not read video duration: {proc.stderr.strip()[-400:]}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def extract_audio(src: str, out_path: Path) -> Path:
    """Mono 16 kHz FLAC: small, lossless, and accepted by Amazon Transcribe."""
    _run(["-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "flac", str(out_path)])
    return out_path


def extract_frames(src: str, out_dir: Path, interval_s: float, width: int) -> list[dict]:
    """Sample one JPEG every `interval_s` seconds. Returns [{"i", "t", "file"}] in time order."""
    out_dir.mkdir(parents=True, exist_ok=True)
    _run([
        "-y", "-i", src,
        "-vf", f"fps=1/{interval_s},scale={width}:-2",
        "-q:v", "5",
        str(out_dir / "f_%05d.jpg"),
    ])
    files = sorted(out_dir.glob("f_*.jpg"))
    return [{"i": i, "t": round(i * interval_s, 2), "file": f.name} for i, f in enumerate(files)]


def frame_at(src: str, t: float, width: int) -> bytes:
    """One JPEG at exactly `t` seconds. Fast seek, so `src` can be a presigned S3 URL."""
    proc = _run(
        ["-ss", f"{max(t, 0):.2f}", "-i", src, "-frames:v", "1",
         "-vf", f"scale={width}:-2", "-q:v", "4", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"],
        binary_out=True,
    )
    if not proc.stdout:
        raise RuntimeError(f"No frame at {t:.1f}s")
    return proc.stdout
