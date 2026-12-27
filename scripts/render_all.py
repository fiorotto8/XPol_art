#!/usr/bin/env python3
"""Simulate the events, draw the shots with Blender, and encode the finished clips.

    python scripts/render_all.py --blender PATH                            # half-size drafts in frames/draft/
    python scripts/render_all.py --blender PATH --quality production       # 1080p60 masters
    python scripts/render_all.py --blender PATH --stills                   # 4K figures
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.release_inventory import ANIMATION_NAMES, STILL_SIZE  # noqa: E402
from scripts.render_profiles import MASTER_FPS, PREVIEW_FPS, PROFILES, expected_frames, validate_encoded_video  # noqa: E402
from scripts.video_watermark import WATERMARK_TAG, text_filter, watermark_filter  # noqa: E402
from visualization.story import STILL_SECONDS  # noqa: E402

EVENTS = ROOT / "frames" / "events.npz"


def blender_jobs(blender: str, jobs: list[list[object]]) -> None:
    """Run the Blender processes side by side; each holds its own scene in memory."""
    command = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "visualization" / "shots.py"), "--"]
    logs = [tempfile.TemporaryFile() for _ in jobs]
    running = [subprocess.Popen([*command, *map(str, job)], stdout=log, stderr=subprocess.STDOUT) for job, log in zip(jobs, logs)]
    codes = [process.wait() for process in running]
    for code, log in zip(codes, logs):
        if code:
            log.seek(0)
            raise RuntimeError(f"Blender failed with code {code}:\n{log.read().decode(errors='replace')[-3000:]}")


def encode(name: str, frames: Path, destination: Path, size: tuple[int, int], fps: int, font: Path, preset: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_suffix(".part.mp4")
    try:
        with tempfile.TemporaryDirectory(prefix="xpol-art-") as folder:
            chain = text_filter(name, size, font, Path(folder))
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", str(fps), "-i", str(frames / "%05d.png"),
                            "-vf", chain, "-metadata", f"comment={WATERMARK_TAG}", "-c:v", "libx264", "-preset", preset,
                            "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(staged)], check=True, cwd=folder)
        validate_encoded_video(staged, size=size, fps=fps, expected_frames=expected_frames(name, fps))
        os.replace(staged, destination)
    finally:
        staged.unlink(missing_ok=True)


def sign(picture: Path, destination: Path, font: Path) -> None:
    """Write a finished figure with the credit line."""
    destination.parent.mkdir(exist_ok=True)
    staged = destination.with_suffix(".part.png")
    with tempfile.TemporaryDirectory(prefix="xpol-art-") as folder:
        shutil.copy(font, Path(folder) / "font")
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(picture), "-vf",
                        watermark_filter(STILL_SIZE, Path(folder)), "-pix_fmt", "rgb24", str(staged)], check=True, cwd=folder)
    os.replace(staged, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blender", default=os.environ.get("BLENDER") or shutil.which("blender"), help="Blender 5.3 executable")
    parser.add_argument("--format", choices=tuple(PROFILES), default="landscape")
    parser.add_argument("--quality", choices=("draft", "production"), default="draft")
    parser.add_argument("--only", action="append", choices=ANIMATION_NAMES)
    parser.add_argument("--stills", action="store_true", help="Draw the 4K figures instead of the clips")
    parser.add_argument("--workers", type=int, default=3, help="Blender processes at a time (each needs about 3 GB)")
    parser.add_argument("--resume", action="store_true", help="Keep frames already drawn; only safe if no code changed")
    args = parser.parse_args()
    if not args.blender or not Path(args.blender).is_file():
        parser.error("name the Blender executable with --blender or the BLENDER variable")
    font = next(Path(args.blender).resolve().parent.glob("*/datafiles/fonts/Inter.woff2"))     # shipped with Blender
    if not EVENTS.is_file():
        EVENTS.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, "-m", "visualization.events", str(EVENTS)], check=True, cwd=ROOT)
    names = args.only or ANIMATION_NAMES

    if args.stills:
        folder = ROOT / "frames" / "stills"
        shutil.rmtree(folder, ignore_errors=True)
        for name in names:
            blender_jobs(args.blender, [[name, EVENTS, folder, *STILL_SIZE, 1, 64, 0, 1, STILL_SECONDS[name]]])
            sign(next(folder.glob(f"{name}_*.png")), ROOT / "figures" / f"{name}.png", font)
            print(f"figures/{name}.png", flush=True)
        return

    profile, draft = PROFILES[args.format], args.quality == "draft"
    size = tuple(side // 2 for side in profile.size) if draft else profile.size
    fps, samples = (PREVIEW_FPS, 16) if draft else (MASTER_FPS, 32)
    output = ROOT / "frames" / "draft" / args.format if draft else ROOT / profile.master_directory
    for name in names:
        frames = ROOT / "frames" / args.quality / args.format / f"{name}_frames"
        if not args.resume:
            shutil.rmtree(frames, ignore_errors=True)
        blender_jobs(args.blender, [[name, EVENTS, frames, *size, fps, samples, part, args.workers] for part in range(args.workers)])
        encode(name, frames, output / f"{name}.mp4", size, fps, font, "fast" if draft else "slow")
        shutil.rmtree(frames)
        print(f"{(output / name).relative_to(ROOT).as_posix()}.mp4", flush=True)


if __name__ == "__main__":
    main()
