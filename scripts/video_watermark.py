"""Text of the animations: the shared credit and, in landscape, the captions and the number on screen."""

from __future__ import annotations

import shutil
from pathlib import Path

from visualization.story import LOOPS, SHOTS, readout

WATERMARK_TEXT = "Davide Fiorina · CC BY 4.0 · github.com/fiorotto8/XPol_art"
WATERMARK_TAG = "xpol-art watermark v3: " + WATERMARK_TEXT.replace(" ·", ",")
STEP = 1 / 30                                   # seconds between changes of the number on screen


def write_text(path: Path, text: str) -> None:
    """FFmpeg 6.1 drops one glyph at the end of a text per extra UTF-8 byte, so add that many spaces."""
    path.write_text(text + " " * (len(text.encode()) - len(text)), encoding="utf-8")


def watermark_filter(size: tuple[int, int], folder: Path) -> str:
    """Small light credit in the top right corner; in portrait it sits below the bar that phone apps draw there."""
    write_text(folder / "credit.txt", WATERMARK_TEXT)
    width, height = size
    margin, top = round(min(size) / 27), 0.145 * height if height > width else min(size) / 27
    return (f"drawtext=fontfile=font:textfile=credit.txt:expansion=none:fontsize={max(8, round(min(size) / 48))}:"
            f"fontcolor=white@0.70:x=w-text_w-{margin}:y={round(top)}")


def text_filter(name: str, size: tuple[int, int], font: Path, folder: Path) -> str:
    """FFmpeg filter chain for one shot; run FFmpeg inside `folder`, which holds the font and the texts."""
    shutil.copy(font, folder / "font")
    duration, captions = SHOTS[name]
    chain = [] if name in LOOPS else [f"fade=t=in:st=0:d=0.5,fade=t=out:st={duration - 0.5}:d=0.5"]
    height = size[1]

    def draw(text: str, start: float, end: float, scale: float, position: str, fade: float) -> None:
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
    return ",".join([*chain, watermark_filter(size, folder)])
