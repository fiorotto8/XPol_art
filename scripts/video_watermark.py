"""Shared, resolution-scaled attribution for every animation encoder."""

from __future__ import annotations


WATERMARK_TEXT = "By Davide Fiorina via Local Qwen3.8"
WATERMARK_TAG = f"xpol-art watermark v1: {WATERMARK_TEXT}"


def watermark_filter(size: tuple[int, int]) -> str:
    """Small light text with a translucent backing, applied after scene rendering.

    Landscape uses the top-right margin. Portrait reserves a credit line
    above the lower UI area; its scene layout must leave this band free.
    """
    width, height = size
    font_size = max(8, round(width / 67.5)) if height > width else max(8, round(height / 45))
    margin = max(4, round(min(width, height) / 45))
    border = max(2, round(font_size / 4))
    if height > width:
        position = "x=(w-text_w)/2:y=h*0.74"
    else:
        position = f"x=w-text_w-{margin}:y={margin}"
    return (
        f"drawtext=font='DejaVu Sans':text='{WATERMARK_TEXT}':"
        f"fontsize={font_size}:fontcolor=white@0.80:"
        f"box=1:boxcolor=black@0.35:boxborderw={border}:{position}"
    )
