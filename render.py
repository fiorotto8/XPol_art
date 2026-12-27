#!/usr/bin/env python3
"""Simulate the events, draw the shots with Blender, and encode them.

    python render.py --blender PATH                 # quick half-size drafts in frames/draft/
    python render.py --blender PATH --production    # 1080p60 clips, then the small clips in animations/
    python render.py --blender PATH --stills        # 4K figures
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from visualization.story import LOOPS, NAMES, SHOTS, STILL_SECONDS, readout

ROOT = Path(__file__).resolve().parent
EVENTS = ROOT / "frames" / "events.npz"
CREDIT = "Davide Fiorina · CC BY 4.0 · github.com/fiorotto8/XPol_art"
STILL_SIZE = (3840, 2160)
#                          1080p60       480p30 MP4  WebP
SIZES = {"landscape": ((1920, 1080), (854, 480), (640, 360)),
         "vertical": ((1080, 1920), (480, 854), (360, 640))}
STEP = 1 / 30                                   # seconds between changes of the number on screen


def write_text(path, text):
    """FFmpeg 6.1 drops one glyph at the end of a text per extra UTF-8 byte, so add that many spaces."""
    path.write_text(text + " " * (len(text.encode()) - len(text)), encoding="utf-8")


def credit_filter(size, folder):
    """Small light credit in the top right corner; in portrait it sits below the bar that phone apps draw there."""
    write_text(folder / "credit.txt", CREDIT)
    width, height = size
    margin, top = round(min(size) / 27), 0.145 * height if height > width else min(size) / 27
    return (f"drawtext=fontfile=font:textfile=credit.txt:expansion=none:fontsize={max(8, round(min(size) / 48))}:"
            f"fontcolor=white@0.70:x=w-text_w-{margin}:y={round(top)}")


def text_filter(name, size, folder):
    """Fades, credit and, in landscape, the captions and the number on screen. FFmpeg must run inside `folder`."""
    duration, captions = SHOTS[name]
    chain = [] if name in LOOPS else [f"fade=t=in:st=0:d=0.5,fade=t=out:st={duration - 0.5}:d=0.5"]
    height = size[1]

    def draw(text, start, end, scale, position, fade):
        path = folder / f"text{len(chain)}.txt"
        # Inter sets the plain hyphen of "X-ray" loosely; U+2011 sits right
        write_text(path, text.replace("X-ray", "X\u2011ray"))
        alpha = f":alpha='clip(min((t-{start})/{fade},({end}-t)/{fade}),0,1)'" if fade else ""
        chain.append(f"drawtext=fontfile=font:textfile={path.name}:expansion=none:fontsize={round(height * scale)}:"
                     f"fontcolor=white@0.94:shadowcolor=black@0.7:shadowx=0:shadowy=2:{position}:"
                     f"enable='gte(t,{start})*lt(t,{end})'{alpha}")

    if height < size[0]:
        for start, end, caption in captions:
            lines = caption.split("\n")
            for i, line in enumerate(lines):
                draw(line, start, end, 0.040, f"x=(w-text_w)/2:y=h*{0.915 - 0.056 * (len(lines) - 1 - i):.3f}-th/2", 0.35)
        shown, since = "", 0.0
        for k in range(round(duration / STEP) + 1):
            now = readout(name, k * STEP) if k * STEP < duration else ""
            if now != shown:
                if shown:
                    draw(shown, round(since - STEP / 4, 4), round(k * STEP - STEP / 4, 4), 0.075, f"x=h*{1 / 27:.4f}:y=h*{1 / 27:.4f}", 0)
                shown, since = now, k * STEP
    return ",".join([*chain, credit_filter(size, folder)])


def ffmpeg(destination, *options, folder=None, frames=None):
    """Write under a temporary name and count the frames, so a failed run never replaces a finished file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = destination.with_suffix(".part" + destination.suffix)
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, options), str(staged)], check=True, cwd=folder)
        if frames:
            found = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames",
                                    "-of", "csv=p=0", str(staged)], check=True, capture_output=True, text=True).stdout.strip()
            if found != str(frames):
                raise RuntimeError(f"{destination.name} has {found} frames instead of {frames}")
        os.replace(staged, destination)
    finally:
        staged.unlink(missing_ok=True)


def encode(name, frames, destination, size, fps, font, preset="slow"):
    with tempfile.TemporaryDirectory(prefix="xpol-art-") as folder:
        shutil.copy(font, Path(folder) / "font")
        ffmpeg(destination, "-framerate", fps, "-i", frames / "%05d.png", "-vf", text_filter(name, size, Path(folder)),
               "-metadata", "comment=" + CREDIT.replace(" ·", ","), "-c:v", "libx264", "-preset", preset, "-crf", 16,
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", folder=folder, frames=round(SHOTS[name][0] * fps))


def sign(picture, destination, font):
    """Write a finished figure with the credit line."""
    with tempfile.TemporaryDirectory(prefix="xpol-art-") as folder:
        shutil.copy(font, Path(folder) / "font")
        ffmpeg(destination, "-i", picture, "-vf", credit_filter(STILL_SIZE, Path(folder)), "-pix_fmt", "rgb24", folder=folder)


def shrink(master, mp4, form):
    """The small MP4 kept in Git, and the WebP that plays inside the README (a GIF would be eight times larger)."""
    _, small, tiny = SIZES[form]
    ffmpeg(mp4, "-i", master, "-an", "-vf", "fps=30,scale={}:{}:flags=lanczos,setsar=1".format(*small), "-c:v", "libx264",
           "-crf", 18, "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", frames=round(SHOTS[mp4.stem][0] * 30))
    ffmpeg(mp4.with_suffix(".webp"), "-i", mp4, "-an", "-map_metadata", -1, "-vf", "fps=20,scale={}:{}:flags=lanczos".format(*tiny),
           "-c:v", "libwebp_anim", "-quality", 60, "-compression_level", 5, "-loop", 0)


def blender(program, jobs):
    """Run the Blender processes side by side; each holds its own scene in memory."""
    command = [program, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "visualization" / "shots.py"), "--"]
    logs = [tempfile.TemporaryFile() for _ in jobs]
    running = [subprocess.Popen([*command, *map(str, job)], stdout=log, stderr=subprocess.STDOUT) for job, log in zip(jobs, logs)]
    codes = [process.wait() for process in running]
    for code, log in zip(codes, logs):
        if code:
            log.seek(0)
            raise RuntimeError(f"Blender failed with code {code}:\n{log.read().decode(errors='replace')[-3000:]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blender", default=os.environ.get("BLENDER") or shutil.which("blender"), help="Blender 5.3 executable")
    parser.add_argument("--production", action="store_true", help="full size and quality, replacing the finished clips")
    parser.add_argument("--stills", action="store_true", help="draw the 4K figures instead of the clips")
    parser.add_argument("--format", choices=tuple(SIZES), default="landscape")
    parser.add_argument("--only", action="append", choices=NAMES)
    parser.add_argument("--workers", type=int, default=3, help="Blender processes at a time (each needs about 3 GB)")
    parser.add_argument("--resume", action="store_true", help="keep frames already drawn; only safe if no code changed")
    args = parser.parse_args()
    if not args.blender or not Path(args.blender).is_file():
        parser.error("name the Blender executable with --blender or the BLENDER variable")
    font = next(Path(args.blender).resolve().parent.glob("*/datafiles/fonts/Inter.woff2"))     # shipped with Blender
    EVENTS.parent.mkdir(exist_ok=True)
    if not EVENTS.is_file():
        subprocess.run([sys.executable, "-m", "visualization.events", str(EVENTS)], check=True, cwd=ROOT)

    for name in args.only or NAMES:
        if args.stills:
            folder = ROOT / "frames" / "stills" / name
            shutil.rmtree(folder, ignore_errors=True)
            blender(args.blender, [[name, EVENTS, folder, *STILL_SIZE, 1, 64, 0, 1, STILL_SECONDS[name]]])
            result = ROOT / "figures" / f"{name}.png"
            sign(next(folder.glob("*.png")), result, font)
        else:
            size = SIZES[args.format][0] if args.production else tuple(side // 2 for side in SIZES[args.format][0])
            fps, samples, preset = (60, 32, "slow") if args.production else (30, 16, "fast")
            home = ROOT / ("animations" if args.production else "frames/draft") / args.format
            folder = ROOT / "frames" / ("production" if args.production else "draft") / args.format / f"{name}_frames"
            if not args.resume:
                shutil.rmtree(folder, ignore_errors=True)
            blender(args.blender, [[name, EVENTS, folder, *size, fps, samples, part, args.workers] for part in range(args.workers)])
            result = home / "1080p60" / f"{name}.mp4" if args.production else home / f"{name}.mp4"
            encode(name, folder, result, size, fps, font, preset)
            if args.production:
                shrink(result, home / "480p30" / f"{name}.mp4", args.format)
        shutil.rmtree(folder)
        print(result.relative_to(ROOT).as_posix(), flush=True)


if __name__ == "__main__":
    main()
