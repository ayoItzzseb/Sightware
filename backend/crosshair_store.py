"""Crosshair Overlay — config & library storage.

Keeps everything under ``backend/data/crosshair/``:

* ``crosshair.json``  — the active crosshair (Simple Sight-compatible schema)
* ``overlay.json``    — hotkeys / ADS / display / whitelist settings
* ``library/*.json``  — saved crosshair presets (Simple Sight-compatible)
* ``library/custom/*.png`` — imported image crosshairs
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading

_LOCK = threading.RLock()

_DATA_DIR = (os.environ.get("VALTIX_DATA_DIR")
             or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
_BASE = os.path.join(_DATA_DIR, "crosshair")
_LIBRARY = os.path.join(_BASE, "library")
_CUSTOM = os.path.join(_BASE, "library", "custom")

CROSSHAIR_DEFAULT = {
    "crosshair": {
        "style": "cross",
        "gap": 2,
        "length": 4,
        "thickness": 2,
        "tint": "#FFFFFFFF",
        "lines": [True, True, True, True],
        "outline": {"thickness": 2, "tint": "#00000080"},
        "dot": {
            "style": "circle",
            "size": 0,
            "tint": "#FFFFFFFF",
            "outline": {"thickness": 0, "tint": "#000000FF"},
        },
    },
    "custom": {"path": "-", "filter": "linear", "scale": 1.0, "tint": "#FFFFFFFF"},
    "pixels": {"data": "", "scale": 1.0, "tint": "#FFFFFFFF"},
}

OVERLAY_DEFAULT = {
    "enabled": True,
    "targetDisplay": "primary",          # primary | all | <index>
    "offsetX": 0,
    "offsetY": 0,
    "scale": 1.0,
    "toggleKey": "F10",
    "toggleKey2": "",
    "enableAds": False,
    "adsAction": "hide",                 # hide | switch
    "adsBehaviour": "hold",              # hold | toggle
    "adsKey": "MOUSE RIGHT",
    "adsKey2": "",
    "adsPath": "",                       # library preset name for switch mode
    "gamepad": False,
    "whitelistEnabled": False,
    "whitelist": [],                     # [{"name": str, "path": str}]
    "quickload": [
        {"name": "Slot 1", "key": "F1", "crosshair": ""},
        {"name": "Slot 2", "key": "F2", "crosshair": ""},
        {"name": "Slot 3", "key": "F3", "crosshair": ""},
        {"name": "Slot 4", "key": "F4", "crosshair": ""},
    ],
}


def _ensure_dirs() -> None:
    first_run = not os.path.isdir(_LIBRARY)
    for p in (_BASE, _LIBRARY, _CUSTOM):
        if not os.path.isdir(p):
            os.makedirs(p, exist_ok=True)
    # library/custom lives inside library, so "empty" means no .json presets
    if first_run and not any(f.endswith(".json") for f in os.listdir(_LIBRARY)):
        _seed_presets()


# A few clean built-in presets so a fresh install has something to load.
# (Your own library and any Simple Sight import go in the same folder.)
_PRESET_SEEDS = {
    "Classic Cross": {
        "crosshair": {"style": "cross", "gap": 3, "length": 6, "thickness": 2,
                      "tint": "#00FF00FF", "lines": [True, True, True, True],
                      "outline": {"thickness": 2, "tint": "#000000FF"},
                      "dot": {"style": "circle", "size": 0, "tint": "#FFFFFFFF",
                              "outline": {"thickness": 0, "tint": "#000000FF"}}},
        "custom": {"path": "-", "filter": "linear", "scale": 1.0, "tint": "#FFFFFFFF"},
        "pixels": {"data": "", "scale": 1.0, "tint": "#FFFFFFFF"},
    },
    "White Dot": {
        "crosshair": {"style": "cross", "gap": 0, "length": 1, "thickness": 2,
                      "tint": "#FFFFFFFF", "lines": [False, False, False, False],
                      "outline": {"thickness": 2, "tint": "#000000FF"},
                      "dot": {"style": "circle", "size": 3, "tint": "#FFFFFFFF",
                              "outline": {"thickness": 2, "tint": "#000000FF"}}},
        "custom": {"path": "-", "filter": "linear", "scale": 1.0, "tint": "#FFFFFFFF"},
        "pixels": {"data": "", "scale": 1.0, "tint": "#FFFFFFFF"},
    },
    "Cyan Ring": {
        "crosshair": {"style": "circle", "gap": 8, "length": 1, "thickness": 2,
                      "tint": "#00E5FFFF", "lines": [True, True, True, True],
                      "outline": {"thickness": 2, "tint": "#000000FF"},
                      "dot": {"style": "circle", "size": 0, "tint": "#FFFFFFFF",
                              "outline": {"thickness": 0, "tint": "#000000FF"}}},
        "custom": {"path": "-", "filter": "linear", "scale": 1.0, "tint": "#FFFFFFFF"},
        "pixels": {"data": "", "scale": 1.0, "tint": "#FFFFFFFF"},
    },
}


def _seed_presets() -> None:
    for name, cfg in _PRESET_SEEDS.items():
        try:
            path = os.path.join(_LIBRARY, f"{name}.json")
            if not os.path.exists(path):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(cfg, f, indent=2)
        except OSError:
            pass


def _read(path: str, default: dict) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _merge(data: dict, defaults: dict) -> dict:
    """Fill missing keys in place (shallow for dicts, recurse one level)."""
    if not isinstance(data, dict):
        data = {}
    for key, val in defaults.items():
        if key not in data:
            data[key] = json.loads(json.dumps(val))
        elif isinstance(val, dict) and isinstance(data[key], dict):
            _merge(data[key], val)
    return data


def _write(path: str, data: dict) -> None:
    """Durably replace a JSON store without exposing a partial write."""
    with _LOCK:
        fd, tmp = tempfile.mkstemp(
            dir=os.path.dirname(path), prefix=".crosshair-store-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass


# ── active crosshair ───────────────────────────────────────────

def get_crosshair() -> dict:
    _ensure_dirs()
    return _merge(_read(os.path.join(_BASE, "crosshair.json"), {}), CROSSHAIR_DEFAULT)


def save_crosshair(cfg: dict) -> None:
    _ensure_dirs()
    clean = json.loads(json.dumps(cfg))
    clean.get("crosshair", {}).pop("svg", None)
    clean.pop("imageData", None)
    _write(os.path.join(_BASE, "crosshair.json"), clean)


# ── overlay settings ───────────────────────────────────────────

def get_overlay_settings() -> dict:
    _ensure_dirs()
    return _merge(_read(os.path.join(_BASE, "overlay.json"), {}), OVERLAY_DEFAULT)


def save_overlay_settings(cfg: dict) -> dict:
    _ensure_dirs()
    merged = _merge(json.loads(json.dumps(cfg)), OVERLAY_DEFAULT)
    _write(os.path.join(_BASE, "overlay.json"), merged)
    return merged


# ── library ────────────────────────────────────────────────────

def _sanitize(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", str(name)).strip()[:80]


def _unique(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def save_to_library(name: str, cfg: dict) -> str | None:
    _ensure_dirs()
    clean = _sanitize(name)
    if not clean:
        return None
    data = json.loads(json.dumps(cfg))
    data.get("crosshair", {}).pop("svg", None)
    data.pop("imageData", None)
    path = _unique(os.path.join(_LIBRARY, f"{clean}.json"))
    try:
        _write(path, data)
        return os.path.splitext(os.path.basename(path))[0]
    except OSError:
        return None


def delete_from_library(name: str) -> bool:
    path = os.path.join(_LIBRARY, f"{_sanitize(name)}.json")
    try:
        if os.path.isfile(path):
            os.remove(path)
            return True
    except OSError:
        pass
    return False


def rename_in_library(name: str, new_name: str) -> bool:
    clean = _sanitize(new_name)
    if not clean:
        return False
    src = os.path.join(_LIBRARY, f"{_sanitize(name)}.json")
    if not os.path.isfile(src):
        return False
    try:
        os.rename(src, _unique(os.path.join(_LIBRARY, f"{clean}.json")))
        return True
    except OSError:
        return False


def library_list() -> list[dict]:
    """[{name, config}] — broken files are skipped."""
    _ensure_dirs()
    out = []
    try:
        for fn in sorted(os.listdir(_LIBRARY)):
            if not fn.endswith(".json"):
                continue
            data = _read(os.path.join(_LIBRARY, fn), {})
            if not isinstance(data, dict) or any(
                    key in data and not isinstance(data[key], dict)
                    for key in ("crosshair", "custom", "pixels")):
                continue
            cfg = _merge(data, CROSSHAIR_DEFAULT)
            out.append({"name": fn[:-5], "config": cfg})
    except OSError:
        pass
    return out


def load_from_library(name: str) -> dict | None:
    fn = _sanitize(name)
    path = os.path.join(_LIBRARY, f"{fn}.json")
    if os.path.isfile(path):
        return _merge(_read(path, {}), CROSSHAIR_DEFAULT)
    path = os.path.join(_CUSTOM, f"{fn}.png")
    if os.path.isfile(path):
        cfg = json.loads(json.dumps(CROSSHAIR_DEFAULT))
        cfg["crosshair"]["style"] = "custom"
        cfg["custom"]["path"] = f"{fn}.png"
        return cfg
    return None


def custom_list() -> list[dict]:
    """[{name, path}] of imported PNG crosshairs."""
    _ensure_dirs()
    out = []
    try:
        for fn in sorted(os.listdir(_CUSTOM)):
            if fn.endswith(".png"):
                out.append({"name": fn[:-4], "path": os.path.join(_CUSTOM, fn)})
    except OSError:
        pass
    return out


def import_pngs(paths: list[str]) -> int:
    _ensure_dirs()
    n = 0
    for src in paths:
        if not str(src).lower().endswith(".png"):
            continue
        try:
            data = _read_safe_png(src)
            dest = _unique(os.path.join(_CUSTOM, os.path.basename(src)))
            _atomic_write_bytes(dest, data)
            n += 1
        except (OSError, ValueError):
            pass
    return n


def _read_safe_png(path: str, max_bytes: int = 10 * 1024 * 1024) -> bytes:
    """Read and validate a bounded PNG before it enters the custom library."""
    import io
    from PIL import Image

    with open(path, "rb") as fh:
        data = fh.read(max_bytes + 1)
    if len(data) > max_bytes or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Image is not a bounded PNG file.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "PNG" or image.width * image.height > 16_000_000:
                raise ValueError("PNG dimensions or format are not supported.")
            image.verify()
    except (OSError, SyntaxError, ValueError) as exc:
        raise ValueError("PNG image is not safe or readable.") from exc
    return data


def _atomic_write_bytes(path: str, data: bytes) -> None:
    import tempfile

    fd, temp_path = tempfile.mkstemp(prefix=".import-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def custom_png_path(filename: str) -> str:
    return os.path.join(_CUSTOM, os.path.basename(str(filename)))


# ── one-click import from Simple Sight / Sightline ─────────────

_SIMPLE_SIGHT_GUESS = ("C:\\Program Files (x86)\\Steam\\steamapps\\common\\"
                       "Simple Sight - Crosshair Overlay\\library")
_SIGHTLINE_GUESS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "sightline", "data", "library")


def detect_import_dir() -> str | None:
    for guess in (_SIMPLE_SIGHT_GUESS, _SIGHTLINE_GUESS):
        if os.path.isdir(guess):
            return guess
    return None


def import_library(source_dir: str) -> dict:
    """Copy every preset + custom png from a Simple Sight-style library folder."""
    result = {"imported": 0, "skipped": 0, "errors": []}
    _ensure_dirs()
    try:
        for fn in sorted(os.listdir(source_dir)):
            if not fn.endswith(".json"):
                continue
            dest = os.path.join(_LIBRARY, fn)
            if os.path.exists(dest):
                result["skipped"] += 1
                continue
            try:
                shutil.copyfile(os.path.join(source_dir, fn), dest)
                result["imported"] += 1
            except OSError as e:
                result["errors"].append(f"{fn}: {e}")
        custom_src = os.path.join(source_dir, "custom")
        if os.path.isdir(custom_src):
            for fn in sorted(os.listdir(custom_src)):
                if not fn.endswith(".png"):
                    continue
                dest = os.path.join(_CUSTOM, fn)
                if os.path.exists(dest):
                    result["skipped"] += 1
                    continue
                try:
                    shutil.copyfile(os.path.join(custom_src, fn), dest)
                    result["imported"] += 1
                except OSError as e:
                    result["errors"].append(f"{fn}: {e}")
    except OSError as e:
        result["errors"].append(str(e))
    return result


# ── preset packs (share the whole library as one zip) ──────────

def export_pack(dest_path: str) -> dict:
    """Zip every library preset + custom png into dest_path."""
    import zipfile
    result = {"presets": 0, "images": 0}
    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(_LIBRARY)):
            if fn.endswith(".json"):
                zf.write(os.path.join(_LIBRARY, fn), "library/" + fn)
                result["presets"] += 1
        if os.path.isdir(_CUSTOM):
            for fn in sorted(os.listdir(_CUSTOM)):
                if fn.endswith(".png"):
                    zf.write(os.path.join(_CUSTOM, fn), "library/custom/" + fn)
                    result["images"] += 1
    return result


def import_pack(src_path: str) -> dict:
    """Safely merge a bounded preset-pack zip. Existing files are skipped."""
    import io
    import tempfile
    import zipfile

    result = {"presets": 0, "images": 0, "skipped": 0}
    _ensure_dirs()
    max_archive = 20 * 1024 * 1024
    max_entries = 200
    max_total = 50 * 1024 * 1024
    max_json = 1 * 1024 * 1024
    max_png = 10 * 1024 * 1024
    pending = []

    try:
        if os.path.getsize(src_path) > max_archive:
            raise ValueError("Preset pack exceeds the 20 MB compressed-size limit.")
        with zipfile.ZipFile(src_path) as zf:
            all_infos = zf.infolist()
            if len(all_infos) > max_entries:
                raise ValueError("Preset pack contains too many entries.")
            infos = [info for info in all_infos if not info.is_dir()]
            total = sum(info.file_size for info in infos)
            if total > max_total:
                raise ValueError("Preset pack exceeds the 50 MB uncompressed limit.")

            seen = set()
            for info in infos:
                name = info.filename.replace("\\", "/")
                parts = name.split("/")
                if (name.startswith("/") or any(p in ("", ".", "..") for p in parts)
                        or parts[0] != "library"):
                    continue
                if len(parts) == 2:
                    folder, filename = "", parts[1]
                elif len(parts) == 3 and parts[1] == "custom":
                    folder, filename = "custom", parts[2]
                else:
                    continue
                ext = os.path.splitext(filename)[1].lower()
                if folder == "custom" and ext == ".png":
                    limit, kind = max_png, "image"
                    dest_dir = _CUSTOM
                elif not folder and ext == ".json":
                    limit, kind = max_json, "preset"
                    dest_dir = _LIBRARY
                else:
                    continue
                if info.file_size > limit or info.file_size <= 0:
                    raise ValueError(f"{filename} exceeds the allowed file size.")
                safe_name = _sanitize(os.path.splitext(filename)[0])
                if not safe_name:
                    continue
                final_name = safe_name + ext
                key = (kind, final_name.casefold())
                if key in seen:
                    raise ValueError("Preset pack contains duplicate filenames.")
                seen.add(key)

                data = zf.read(info)
                if kind == "preset":
                    try:
                        parsed = json.loads(data.decode("utf-8"))
                    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
                        raise ValueError(f"{filename} is not valid UTF-8 JSON.") from exc
                    if not isinstance(parsed, dict):
                        raise ValueError(f"{filename} must contain a JSON object.")
                    if any(key in parsed and not isinstance(parsed[key], dict)
                           for key in ("crosshair", "custom", "pixels")):
                        raise ValueError(f"{filename} has an invalid preset structure.")
                    # Reject unreasonable nesting/complexity before saving.
                    if len(data) > max_json:
                        raise ValueError(f"{filename} is too large.")
                else:
                    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                        raise ValueError(f"{filename} is not a valid PNG file.")
                    _validate_png_bytes(data, filename)
                pending.append((dest_dir, final_name, data, kind))

        # Write only after the complete archive has passed validation.
        for dest_dir, filename, data, kind in pending:
            dest = os.path.join(dest_dir, filename)
            if os.path.exists(dest):
                result["skipped"] += 1
                continue
            fd, temp_path = tempfile.mkstemp(prefix=".import-", dir=dest_dir)
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(temp_path, dest)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            result["images" if kind == "image" else "presets"] += 1
        return result
    except (OSError, zipfile.BadZipFile, ValueError, RecursionError) as exc:
        result["error"] = str(exc)
        return result


def _validate_png_bytes(data: bytes, filename: str = "image.png") -> None:
    import io
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "PNG" or image.width * image.height > 16_000_000:
                raise ValueError(f"{filename} has unsupported image dimensions or format.")
            image.verify()
    except (OSError, SyntaxError, ValueError) as exc:
        raise ValueError(f"{filename} is not a safe, readable PNG image.") from exc


# ── per-app crosshair memory ───────────────────────────────────

_PER_APP_FILE = os.path.join(_BASE, "per-app.json")


def get_per_app() -> dict:
    """{windowTitle: presetName} — crosshair switched in per whitelisted app."""
    return _read(_PER_APP_FILE, {}) or {}


def set_per_app(mapping: dict) -> None:
    _write(_PER_APP_FILE, mapping or {})
