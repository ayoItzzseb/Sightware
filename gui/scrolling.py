"""Platform-normalized, pixel-based scrolling helpers for Tk canvas widgets.

The functions in this module are independent of Tk so their scroll math can
be regression-tested in headless CI.
"""
from __future__ import annotations

import math
import sys
from typing import Any


def wheel_delta_pixels(
    delta: object,
    num: object = None,
    *,
    platform: str | None = None,
    pixels_per_detent: float = 36.0,
) -> float:
    """Convert Tk wheel events into signed pixel movement.

    Negative pixels move the viewport up; positive pixels move it down.
    Windows reports 120 units per wheel detent, macOS reports small deltas,
    and X11 commonly uses Button-4/Button-5 instead of a delta value.
    """
    try:
        distance = float(pixels_per_detent)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(distance) or distance <= 0:
        return 0.0

    if num == 4:
        return -distance
    if num == 5:
        return distance

    try:
        amount = float(delta)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(amount) or amount == 0:
        return 0.0

    system = (platform or sys.platform).lower()
    detents = amount if system == "darwin" else amount / 120.0
    return -detents * distance


def consume_wheel_pixels(remainder: float, delta: float) -> tuple[int, float]:
    """Return whole pixels to apply and retain sub-pixel movement."""
    try:
        old = float(remainder)
        amount = float(delta)
    except (TypeError, ValueError):
        return 0, 0.0
    if not math.isfinite(old):
        old = 0.0
    if not math.isfinite(amount):
        return 0, old

    if old and amount and (old > 0) != (amount > 0):
        old = 0.0
    total = old + amount
    whole = math.trunc(total)
    return whole, total - whole


def _scroll_metrics(canvas: Any) -> tuple[float, float, float, float] | None:
    """Return (region_top, region_height, viewport_height, current_top)."""
    try:
        raw = canvas.cget("scrollregion")
        if isinstance(raw, (tuple, list)):
            values = [float(value) for value in raw]
        else:
            values = [float(value) for value in str(raw).replace(",", " ").split()]
        if len(values) != 4:
            return None

        _left, top, _right, bottom = values
        content_height = bottom - top
        viewport_height = float(canvas.winfo_height())
        if (not all(math.isfinite(value) for value in
                    (top, content_height, viewport_height))
                or content_height <= viewport_height + 1
                or viewport_height <= 0):
            return None

        first = float(canvas.yview()[0])
        current_top = top + first * content_height
        return top, content_height, viewport_height, current_top
    except (AttributeError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def canvas_can_scroll(canvas: Any, delta_pixels: float) -> bool:
    """Whether a canvas can move in the requested direction."""
    try:
        amount = float(delta_pixels)
        if not math.isfinite(amount) or amount == 0:
            return False
        metrics = _scroll_metrics(canvas)
        if metrics is None:
            return False
        top, content_height, viewport_height, current_top = metrics
        max_top = top + content_height - viewport_height
        target = min(max_top, max(top, current_top + amount))
        return abs(target - current_top) >= 0.01
    except (TypeError, ValueError):
        return False


def scroll_canvas_pixels(canvas: Any, delta_pixels: float) -> bool:
    """Move a canvas by a bounded number of pixels without unit snapping."""
    try:
        amount = float(delta_pixels)
        if not math.isfinite(amount) or amount == 0:
            return False
        metrics = _scroll_metrics(canvas)
        if metrics is None:
            return False
        top, content_height, viewport_height, current_top = metrics
        max_top = top + content_height - viewport_height
        target = min(max_top, max(top, current_top + amount))
        if abs(target - current_top) < 0.01:
            return False
        fraction = (target - top) / content_height
        canvas.yview_moveto(max(0.0, min(1.0, fraction)))
        return True
    except (AttributeError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
