"""VALORANT crosshair share-code codec.

Parses the community-documented semicolon format, e.g.
    0;P;c;5;o;1;d;1;z;3;f;0;0t;1;0l;3;0o;2;0a;1;0f;0;1b;0
into Sightware's crosshair config (and back). Pure string work — no game
interaction of any kind.

Colour index mapping (in-game colour picker order):
    0 white · 1 green · 2 yellow · 3 orange · 4 pink · 5 cyan · 6 red · 7 purple
Outer-line keys (1t/1l/1o/1a) have no equivalent in Sightware's single-ring
model and are ignored on import.
"""
from __future__ import annotations

# In-game colour picker order (verified against community decoder):
# 0 white, 1 green, 2 yellow green, 3 green yellow, 4 yellow, 5 cyan,
# 6 pink, 7 red. Index 8 = custom colour carried in the u; key.
COLORS = ["#FFFFFF", "#00FF00", "#7FFF00", "#DFFF00",
          "#FFFF00", "#00FFFF", "#FF00FF", "#FF0000"]

_BASE = {
    "crosshair": {
        "style": "cross", "gap": 2, "length": 4, "thickness": 2,
        "tint": "#FFFFFFFF", "lines": [True, True, True, True],
        "outline": {"thickness": 2, "tint": "#000000FF"},
        "dot": {"style": "circle", "size": 0, "tint": "#FFFFFFFF",
                "outline": {"thickness": 0, "tint": "#000000FF"}},
    },
    "custom": {"path": "-", "filter": "linear", "scale": 1.0,
               "tint": "#FFFFFFFF"},
    "pixels": {"data": "", "size": 32, "scale": 1.0, "tint": "#FFFFFFFF"},
}


def _rgba_to_hex8(r, g, b, a=255):
    return f"#{int(r):02X}{int(g):02X}{int(b):02X}{int(a):02X}"


def _hex8_rgb(tint: str):
    h = str(tint or "").lstrip("#")
    if len(h) >= 6:
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            pass
    return 255, 255, 255


def _hex8_alpha(tint: str) -> int:
    h = str(tint or "").lstrip("#")
    if len(h) == 8:
        try:
            return int(h[6:8], 16)
        except ValueError:
            return 255
    return 255


def decode(code: str) -> dict | None:
    return decode_with_info(code)[0]


def decode_with_info(code: str):
    """(config | None, human summary of what was found)"""
    if not code:
        return None, "empty code"
    parts = [p.strip() for p in str(code).replace("\n", ";").split(";") if p.strip() != ""]
    if len(parts) < 4 or parts[0] != "0":
        return None, "not a crosshair code (must start with 0;)"
    KNOWN = {"c", "o", "d", "z", "f", "m", "h", "t",
             "0t", "0l", "0o", "0a", "0f", "0s",
             "1t", "1l", "1o", "1a", "1f", "1s", "1b", "u", "w"}
    kv = {}
    # scan for known keys anywhere — tolerates 0;P / 0;S prefixes and any
    # future markers without breaking pair alignment
    i = 1
    while i < len(parts) - 1:
        if parts[i] in KNOWN:
            kv[parts[i]] = parts[i + 1]
            i += 2
        else:
            i += 1

    def num(key, default):
        try:
            import math
            value = float(kv.get(key, default))
            return value if math.isfinite(value) else default
        except (TypeError, ValueError):
            return default

    import copy
    cfg = copy.deepcopy(_BASE)
    c = cfg["crosshair"]
    summary = []

    idx = int(num("c", 0))
    if idx == 8 and kv.get("u"):
        uhex = str(kv["u"]).strip()
        if len(uhex) >= 6:
            c["tint"] = ("#" + uhex[:6].upper()) + "FF"
    elif 0 <= idx < len(COLORS):
        c["tint"] = COLORS[idx] + "FF"

    # Sightware has one ring of lines; VALORANT has inner (0*) AND outer (1*).
    # Prefer the inner set when it is visible, otherwise fall back to the
    # outer set — many real codes are outer-line-only.
    inner_alpha = max(num("0a", 1), 0)
    inner_len = num("0l", 0)
    outer_alpha = max(num("1a", 0), 0)
    outer_len = num("1l", 0)

    if inner_alpha > 0 and inner_len > 0:
        src = ("0t", "0l", "0o", inner_alpha)
    elif outer_alpha > 0 and outer_len > 0:
        src = ("1t", "1l", "1o", outer_alpha)
    else:
        src = None

    if src is not None:
        kt, kl, ko, ka = src
        c["thickness"] = max(num(kt, 2), 0.1)
        c["length"] = max(num(kl, 4), 0)
        c["gap"] = max(num(ko, 2), 0)
        r, g, b = _hex8_rgb(c["tint"])
        c["tint"] = _rgba_to_hex8(r, g, b, int(ka * 255))
        c["lines"] = [True, True, True, True]
        summary.append(f"inner lines: length {c['length']:g}, gap {c['gap']:g}, "
                       f"thickness {c['thickness']:g}")
    else:
        c["lines"] = [False, False, False, False]
        if outer_alpha > 0 or outer_len > 0:
            summary.append("outer lines were present but hidden by opacity")
        summary.append("no visible cross lines in this code")

    # outlines: h = enabled (0/1), t = thickness, o = opacity (0-1).
    # h defaults to on when o > 0 (most codes omit h).
    h_on = num("h", 1) >= 0.5
    o = max(num("o", 0), 0)
    if h_on and o > 0:
        c["outline"]["thickness"] = max(num("t", 1), 1)
        c["outline"]["tint"] = "#000000FF"
    else:
        c["outline"]["thickness"] = 0
        c["outline"]["tint"] = "#00000000"

    # center dot: d is dot opacity (0-1), z is dot size
    d_op = num("d", 0)
    z = num("z", 0)
    if d_op > 0 and z > 0:
        c["dot"]["size"] = max(z, 1)
        c["dot"]["tint"] = _rgba_to_hex8(*_hex8_rgb(c["tint"]),
                                         int(d_op * 255))
    else:
        c["dot"]["size"] = 0
    summary.append(f"colour: {COLORS[idx] if 0 <= idx < len(COLORS) else '?'}")
    summary.append(f"center dot: {'on, size ' + format(z, 'g') if c['dot']['size'] else 'off'}")
    return cfg, "; ".join(summary)


def encode(cfg: dict) -> str | None:
    """Config dict → share code (inner lines + dot + colour)."""
    c = (cfg or {}).get("crosshair", {})
    if c.get("style") not in ("cross", "circle"):
        return None
    r, g, b = _hex8_rgb(c.get("tint", "#FFFFFFFF"))
    # exact palette match first, else nearest; custom colours become c;8+u
    best_i, best_d = 8, 1e9
    for i, col in enumerate(COLORS):
        cr, cg, cb = _hex8_rgb(col)
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d == 0:
            best_i, best_d = i, 0
            break
        if d < best_d:
            best_i, best_d = i, d
    if best_d > 3 * 3:
        best_i = 8

    a = _hex8_alpha(c.get("tint", "#FFFFFFFF")) / 255
    dot = c.get("dot", {}) or {}
    outline = c.get("outline") or {}
    o_thickness = float(outline.get("thickness", 0) or 0)
    o_alpha = _hex8_alpha(outline.get("tint", "#000000FF")) / 255 \
        if o_thickness > 0 else 0

    parts = ["0", "P"]
    if best_i == 8:
        r8, g8, b8 = _hex8_rgb(c.get("tint", "#FFFFFFFF"))
        parts += ["c", "8", "u", f"{r8:02X}{g8:02X}{b8:02X}FF"]
    else:
        parts += ["c", str(best_i)]
    if o_thickness > 0:
        parts += ["h", "1", "t", f"{o_thickness:g}", "o", f"{o_alpha:g}"]
    else:
        parts += ["h", "0", "o", "0"]
    parts += ["d", "1" if float(dot.get("size", 0) or 0) >= 1 else "0",
              "z", f"{float(dot.get('size', 0) or 0):g}",
              "f", "0",
              "0t", f"{float(c.get('thickness', 2) or 2):g}",
              "0l", f"{float(c.get('length', 4) or 0):g}",
              "0o", f"{float(c.get('gap', 2) or 0):g}",
              "0a", f"{a:g}",
              "0f", "0",
              "1b", "0"]
    return ";".join(parts)
