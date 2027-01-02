"""Headless regression checks for smooth, platform-normalized scrolling.

Run with: python -I tests/smoke_scrolling.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui.scrolling import (  # noqa: E402
    canvas_can_scroll,
    consume_wheel_pixels,
    scroll_canvas_pixels,
    wheel_delta_pixels,
)


class FakeCanvas:
    def __init__(self, *, region=(0, 0, 300, 1000), height=100):
        self.region = region
        self.height = height
        self.top = float(region[1])

    def cget(self, key):
        assert key == "scrollregion"
        return " ".join(str(value) for value in self.region)

    def winfo_height(self):
        return self.height

    def yview(self):
        _left, top, _right, bottom = self.region
        total = bottom - top
        first = (self.top - top) / total
        last = min(1.0, first + self.height / total)
        return first, last

    def yview_moveto(self, fraction):
        _left, top, _right, bottom = self.region
        total = bottom - top
        self.top = top + max(0.0, min(1.0, float(fraction))) * total
        self.top = min(self.top, bottom - self.height)


def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(name)
    print(f"[OK] {name}")


def main() -> int:
    check("Windows positive wheel delta moves viewport up",
          math.isclose(wheel_delta_pixels(120, platform="win32"), -36.0))
    check("Windows negative wheel delta moves viewport down",
          math.isclose(wheel_delta_pixels(-120, platform="win32"), 36.0))
    check("Windows high-resolution delta scales proportionally",
          math.isclose(wheel_delta_pixels(30, platform="win32"), -9.0))
    check("macOS small delta is normalized",
          math.isclose(wheel_delta_pixels(1, platform="darwin"), -36.0))
    check("X11 Button-4 moves viewport up",
          math.isclose(wheel_delta_pixels(0, 4, platform="linux"), -36.0))
    check("X11 Button-5 moves viewport down",
          math.isclose(wheel_delta_pixels(0, 5, platform="linux"), 36.0))
    check("zero and invalid wheel deltas are ignored",
          wheel_delta_pixels(0, platform="win32") == 0
          and wheel_delta_pixels("bad", platform="win32") == 0)

    remainder = 0.0
    applied = []
    for _ in range(4):
        whole, remainder = consume_wheel_pixels(remainder, 0.25)
        applied.append(whole)
    check("sub-pixel wheel input accumulates without being lost",
          applied == [0, 0, 0, 1] and math.isclose(remainder, 0.0))
    whole, remainder = consume_wheel_pixels(0.75, -0.5)
    check("reversing direction clears stale fractional movement",
          whole == 0 and math.isclose(remainder, -0.5))
    whole, remainder = consume_wheel_pixels(remainder, -0.5)
    check("reversed fractional movement accumulates correctly",
          whole == -1 and math.isclose(remainder, 0.0))

    canvas = FakeCanvas()
    check("canvas reports room to scroll down",
          canvas_can_scroll(canvas, 20))
    check("canvas cannot scroll past its top edge",
          not canvas_can_scroll(canvas, -20))
    check("pixel scrolling moves by the requested distance",
          scroll_canvas_pixels(canvas, 36)
          and math.isclose(canvas.top, 36.0))
    check("pixel scrolling clamps at the bottom edge",
          scroll_canvas_pixels(canvas, 5000)
          and math.isclose(canvas.top, 900.0))
    check("canvas does not consume movement beyond its bottom edge",
          not scroll_canvas_pixels(canvas, 10))
    check("canvas can scroll back up",
          scroll_canvas_pixels(canvas, -12)
          and math.isclose(canvas.top, 888.0))

    short = FakeCanvas(region=(0, 0, 300, 90), height=100)
    check("non-overflowing canvas does not capture wheel input",
          not canvas_can_scroll(short, 20)
          and not scroll_canvas_pixels(short, 20))

    print("\nAll scrolling checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
