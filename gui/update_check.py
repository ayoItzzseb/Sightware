"""Sightware GUI — GitHub update checker & self-updater (Redesign Prototype).

Updates use a published GitHub release when available, otherwise a specific
commit from the main branch. The archive is staged and version-checked before
installation; existing files are backed up so a failed replacement can roll back.

Purely opt-in: nothing runs unless the user asks for it (or enabled the
"Automatic updates" setting).
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

APP_ROOT = Path(__file__).resolve().parents[1]
VERSION_PATH = APP_ROOT / "VERSION"
DEFAULT_REPO = "ayoItzzseb/Sightware"

# never overwritten by an update
PRESERVE = ("backend/data", ".valtix", ".env", ".sightware", "logs", "docs", "__pycache__")


def current_version() -> str:
    try:
        return VERSION_PATH.read_text(encoding="utf-8").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _parse(ver: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", ver or "")
    values = [int(n) for n in nums[:4]]
    return tuple((values + [0, 0, 0, 0])[:4])


def _repo() -> str:
    repo = os.getenv("UPDATE_REPO", DEFAULT_REPO).strip()
    return repo if re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo) else DEFAULT_REPO


def _remote_version(repo: str | None = None, timeout: float = 6.0) -> str | None:
    import requests
    repo = repo or _repo()
    # Only advertise updates that have a published release tag. A moving
    # branch is not a reproducible update target.
    resp = requests.get(
        f"https://api.github.com/repos/{repo}/releases/latest",
        timeout=timeout, headers={"Accept": "application/vnd.github+json"})
    if resp.ok:
        tag = (resp.json() or {}).get("tag_name") or ""
        if tag.strip("vV "):
            return tag.lstrip("vV").strip()
    # No published release yet: use the repository's VERSION file. The
    # installer resolves main to a commit SHA before downloading its archive.
    version_resp = requests.get(
        f"https://raw.githubusercontent.com/{repo}/main/VERSION",
        timeout=timeout)
    return version_resp.text.strip() if version_resp.ok else None

def check_for_update(repo: str | None = None, timeout: float = 6.0) -> dict:
    """Return update status for the configured or explicitly supplied repo."""
    if getattr(sys, "frozen", False):
        return {"status": "unsupported",
                "message": "In-app updates are not available in packaged builds yet. "
                           "Download the latest Sightware release instead."}
    repo_name = repo or _repo()
    if not re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo_name):
        return {"status": "error", "message": "Invalid update repository name."}
    mine = current_version()
    try:
        latest = _remote_version(repo_name, timeout)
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
    # Windows paths are case-insensitive; preserve user data even if an
    # archive entry changes the casing of a protected directory or file.
    rel = rel_posix.replace("\\", "/").rstrip("/").casefold()
    for keep in PRESERVE:
        protected = keep.casefold()
        if rel == protected or rel.startswith(protected + "/"):
            return True
    return False


def _is_reparse_point(path: Path) -> bool:
    """Detect links/junctions without following them."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    is_junction = getattr(os.path, "isjunction", lambda _path: False)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & reparse) or is_junction(path)


def _safe_update_target(rel: Path) -> Path:
    """Resolve an archive-relative target while refusing redirected ancestors."""
    if rel.is_absolute() or any(part in ("", ".", "..") for part in rel.parts):
        raise ValueError("Release archive contains an unsafe file path.")
    root = APP_ROOT.resolve()
    target = root.joinpath(*rel.parts)
    current = root
    for part in rel.parts:
        current = current / part
        if _is_reparse_point(current):
            raise ValueError("Update refused to follow a symlink or junction in the installation path.")
    try:
        resolved_parent = target.parent.resolve()
        root_key = os.path.normcase(os.path.abspath(root))
        parent_key = os.path.normcase(os.path.abspath(resolved_parent))
        if os.path.commonpath((root_key, parent_key)) != root_key:
            raise ValueError("Update target resolves outside the application directory.")
    except (OSError, ValueError) as exc:
        if isinstance(exc, ValueError) and "outside" in str(exc):
            raise
        raise ValueError("Update target could not be safely resolved.") from exc
    return target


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
        url = None
        release_tag = ""
        if release_resp.ok:
            release = release_resp.json() or {}
            release_tag = str(release.get("tag_name") or "")
            if _parse(release_tag.lstrip("vV")) == _parse(latest):
                candidate = release.get("zipball_url")
                if isinstance(candidate, str) and candidate.startswith("https://api.github.com/"):
                    url = candidate

        if url:
            say(f"Downloading release {release_tag}…")
        else:
            say("Resolving main branch to an exact commit…")
            commit_resp = requests.get(
                f"https://api.github.com/repos/{repo}/commits/main",
                timeout=15, headers={"Accept": "application/vnd.github+json"})
            commit_resp.raise_for_status()
            commit_sha = str((commit_resp.json() or {}).get("sha") or "")
            if not re.fullmatch(r"[0-9a-fA-F]{40}", commit_sha):
                raise ValueError("GitHub returned an invalid commit identifier.")
            pinned_version = requests.get(
                f"https://raw.githubusercontent.com/{repo}/{commit_sha}/VERSION",
                timeout=15)
            pinned_version.raise_for_status()
            if _parse(pinned_version.text.strip()) != _parse(latest):
                raise ValueError("The main branch changed since the update check. Check again.")
            url = f"https://api.github.com/repos/{repo}/zipball/{commit_sha}"
            say(f"Downloading commit {commit_sha[:12]}…")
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
            all_infos = zf.infolist()
            if len(all_infos) > 5000:
                raise ValueError("Release archive contains too many entries.")
            infos = []
            root_names = set()
            seen_paths = set()
            reserved_names = {"CON", "PRN", "AUX", "NUL",
                               "CONIN$", "CONOUT$", "CLOCK$",
                               *(f"COM{i}" for i in range(1, 10)),
                               *(f"LPT{i}" for i in range(1, 10)),
                               *(f"COM{i}" for i in ("¹", "²", "³")),
                               *(f"LPT{i}" for i in ("¹", "²", "³"))}
            for info in all_infos:
                name = info.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                if (not parts or name.startswith("/") or
                    any(part in ("", ".", "..") for part in parts) or
                    any(":" in part or part.endswith((".", " "))
                        or any(ch in part for ch in '<>:"|?*')
                        or part.split(".", 1)[0].upper() in reserved_names
                        for part in parts)):
                    raise ValueError("Release archive contains an unsafe file path.")
                path_key = "/".join(parts).casefold()
                if path_key in seen_paths:
                    raise ValueError("Release archive contains duplicate Windows paths.")
                seen_paths.add(path_key)
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000 or (mode and mode not in (0o100000, 0o040000)):
                    raise ValueError("Release archive contains an unsupported file type.")
                root_names.add(parts[0])
                if not info.is_dir():
                    infos.append(info)
            uncompressed = sum(i.file_size for i in infos)
            if uncompressed > 250 * 1024 * 1024:
                raise ValueError("Release archive expands beyond the 250 MB safety limit.")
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

        # Validate every destination before the first replacement. Recheck at
        # use time below to reduce the opportunity for a local link swap.
        targets = [(src, rel, _safe_update_target(rel)) for src, rel in staged]
        say("Installing release…")
        for src, rel, dest in targets:
            dest = _safe_update_target(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest = _safe_update_target(rel)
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
