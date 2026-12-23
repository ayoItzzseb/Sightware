"""Sightware GUI — GitHub update checker & self-updater (Redesign Prototype).

Source of truth: the VERSION file on the repository's main branch.
When a newer version is published, Sightware can update itself in place:

* downloads the repo ZIP from codeload.github.com
* extracts it and overlays every file EXCEPT user data
  (backend/data/, .valtix/, .env, logs)
* the caller then restarts the app

Purely opt-in: nothing runs unless the user asks for it (or enabled the
"Automatic updates" setting).
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import PurePosixPath
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
VERSION_PATH = APP_ROOT / "VERSION"
DEFAULT_REPO = "ayoItzzseb/Sightware"

# never overwritten by an update
PRESERVE = ("backend/data", ".valtix", ".env", "docs", "__pycache__")


def current_version() -> str:
    try:
        return VERSION_PATH.read_text(encoding="utf-8").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _parse(ver: str) -> tuple[int, ...]:
    import re
    nums = re.findall(r"\d+", ver or "")
    return tuple(int(n) for n in nums[:4]) or (0,)


def _repo() -> str:
    repo = os.getenv("UPDATE_REPO", DEFAULT_REPO).strip()
    import re
    return repo if re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo) else DEFAULT_REPO


def _remote_version(repo: str | None = None, timeout: float = 6.0) -> str | None:
    import requests
    repo = repo or _repo()
    # Only advertise updates that have a published release tag. A moving
    # branch is not a reproducible update target.
    resp = requests.get(
        f"https://api.github.com/repos/{repo}/releases/latest",
        timeout=timeout, headers={"Accept": "application/vnd.github+json"})
    if not resp.ok:
        return None
    tag = (resp.json() or {}).get("tag_name") or ""
    return tag.lstrip("vV").strip() or None

def check_for_update(repo: str | None = None, timeout: float = 6.0) -> dict:
    """Returns {status, message, latest?}. status:
    update_available | up_to_date | error | no_repo"""
    if getattr(sys, "frozen", False):
        return {"status": "unsupported",
                "message": "In-app updates are not available in packaged builds yet. "
                           "Download the latest Sightware release instead."}
    mine = current_version()
    try:
        latest = _remote_version(repo or _repo(), timeout)
    except Exception as e:
        return {"status": "error", "message": f"Update check failed: {e}"}
    if not latest:
        return {"status": "error", "message": "Could not reach the update source."}
    if _parse(latest) > _parse(mine):
        return {"status": "update_available",
                "message": f"Update available: v{latest} (you have v{mine})",
                "latest": latest}
    return {"status": "up_to_date",
            "message": f"Sightware v{mine} is up to date."}


# ── self-update ────────────────────────────────────────────────

def _preserve(rel_posix: str) -> bool:
    rel = rel_posix.replace("\\", "/").rstrip("/")
    for keep in PRESERVE:
        if rel == keep or rel.startswith(keep + "/"):
            return True
    return False


def perform_update(latest: str | None = None, log=None) -> dict:
    """Install a published, version-pinned release into a source checkout.

    Files are staged and verified before replacement. If replacement fails,
    files already replaced during this attempt are restored from backups.
    """
    if getattr(sys, "frozen", False):
        return {"ok": False,
                "message": "In-app updates are not available in packaged builds yet. "
                           "Download the latest Sightware release instead."}
    import requests

    def say(msg):
        if log:
            try:
                log(msg)
            except Exception:
                pass

    if not latest or not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z._+-]{0,63}", latest):
        return {"ok": False, "message": "A valid published release version is required."}

    repo = _repo()
    tag = latest if latest.lower().startswith("v") else f"v{latest}"
    work = Path(tempfile.mkdtemp(prefix="sightware-update-", dir=str(APP_ROOT)))
    archive = work / "release.zip"
    stage = work / "stage"
    backup = work / "backup"
    replaced: list[tuple[Path, Path | None]] = []
    try:
        say(f"Resolving published release {latest}…")
        release_resp = requests.get(
            f"https://api.github.com/repos/{repo}/releases/latest",
            timeout=15, headers={"Accept": "application/vnd.github+json"})
        release_resp.raise_for_status()
        release = release_resp.json() or {}
        release_tag = str(release.get("tag_name") or "")
        if _parse(release_tag.lstrip("vV")) != _parse(latest):
            raise ValueError("The published release changed since the update check. Check again.")
        url = release.get("zipball_url")
        if not isinstance(url, str) or not url.startswith("https://api.github.com/"):
            raise ValueError("GitHub did not provide a trusted release archive URL.")
        say(f"Downloading release {release_tag}…")
        with requests.get(url, timeout=60, stream=True) as resp:
            resp.raise_for_status()
            total = 0
            with archive.open("wb") as fh:
                for chunk in resp.iter_content(1 << 16):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > 100 * 1024 * 1024:
                        raise ValueError("Release archive exceeds the 100 MB download limit.")
                    fh.write(chunk)

        say("Validating release archive…")
        stage.mkdir()
        with zipfile.ZipFile(archive) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > 5000:
                raise ValueError("Release archive contains too many files.")
            uncompressed = sum(i.file_size for i in infos)
            if uncompressed > 250 * 1024 * 1024:
                raise ValueError("Release archive expands beyond the 250 MB safety limit.")
            root_names = set()
            for info in infos:
                name = info.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                if (not parts or name.startswith("/") or
                    any(part in ("", ".", "..") for part in parts) or
                    (len(parts[0]) > 0 and ":" in parts[0])):
                    raise ValueError("Release archive contains an unsafe file path.")
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise ValueError("Release archive contains an unsupported symbolic link.")
                root_names.add(parts[0])
            if len(root_names) != 1:
                raise ValueError("Release archive has an unexpected directory layout.")
            zf.extractall(stage)

        roots = [p for p in stage.iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise ValueError("Release archive has an unexpected directory layout.")
        source = roots[0]
        version_file = source / "VERSION"
        if not version_file.is_file():
            raise ValueError("Release archive is missing VERSION.")
        archive_version = version_file.read_text(encoding="utf-8").strip()
        if _parse(archive_version) != _parse(latest):
            raise ValueError(
                f"Release version mismatch: expected {latest}, archive contains {archive_version}.")

        files = []
        for src in source.rglob("*"):
            if not src.is_file():
                continue
            rel = src.relative_to(source)
            if _preserve(rel.as_posix()):
                continue
            files.append((src, rel))
        if not files:
            raise ValueError("Release archive contains no installable files.")

        say("Staging release files…")
        backup.mkdir()
        staged = []
        for src, rel in files:
            target = stage / "ready" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            staged.append((target, rel))

        say("Installing release…")
        for src, rel in staged:
            dest = APP_ROOT / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            saved = None
            if dest.exists():
                saved = backup / rel
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
            try:
                os.replace(src, dest)
            except Exception:
                if saved and saved.exists():
                    shutil.copy2(saved, dest)
                raise
            replaced.append((dest, saved))

        return {"ok": True,
                "message": f"Updated to v{archive_version} ({len(replaced)} files). Restart to finish."}
    except Exception as e:
        rollback_errors = []
        for dest, saved in reversed(replaced):
            try:
                if saved and saved.exists():
                    shutil.copy2(saved, dest)
                elif dest.exists():
                    dest.unlink()
            except OSError as rollback_error:
                rollback_errors.append(str(rollback_error))
        suffix = (" Rollback was incomplete: " + "; ".join(rollback_errors[:3])
                  if rollback_errors else " Previous files were restored.")
        return {"ok": False, "message": f"Update failed: {e}.{suffix}"}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def restart_app() -> None:
    """Relaunch Sightware from source (source-run installs only)."""
    import subprocess
    import sys
    if getattr(sys, "frozen", False):
        raise OSError("Auto-restart is only supported for source installs.")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw if pythonw.is_file() else sys.executable)
    subprocess.Popen([exe, str(APP_ROOT / "run.py")], cwd=str(APP_ROOT),
                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                     if os.name == "nt" else 0)
