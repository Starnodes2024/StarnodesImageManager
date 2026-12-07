"""Small FFmpeg helpers for video dimensions and real-frame thumbnails."""
import subprocess

import imageio_ffmpeg


def probe(path: str) -> tuple[int, int]:
    """Read video dimensions without retaining a decoder process."""
    reader = None
    try:
        reader = imageio_ffmpeg.read_frames(path, pix_fmt="rgb24")
        meta = next(reader)
        width, height = meta.get("size", (0, 0))
        return int(width), int(height)
    finally:
        if reader is not None:
            reader.close()


def extract_frame(path: str):
    """Decode one representative frame and return a detached PIL RGB image.

    Try one second in for a useful preview, then the first frame for very short
    or unusually timestamped videos. No shell is involved and FFmpeg is bounded
    by a timeout so a broken file cannot hold a thumbnail worker forever.
    """
    from PIL import Image
    import io

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    errors = []
    for seconds in ("1", "0"):
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", seconds,
               "-i", path, "-frames:v", "1", "-f", "image2pipe",
               "-vcodec", "png", "-"]
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=45,
                                    check=False, shell=False)
            if result.returncode == 0 and result.stdout:
                with Image.open(io.BytesIO(result.stdout)) as frame:
                    return frame.convert("RGB")
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            errors.append(detail or f"FFmpeg exited with code {result.returncode}")
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError("Could not extract a video frame: " + " | ".join(errors))
