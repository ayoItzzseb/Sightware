"""Focused regression checks for the stabilization follow-up.

Run with: python -I tests/smoke_regressions.py
All persistent test data is created under a temporary directory.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

_TEST_DATA = tempfile.TemporaryDirectory(prefix="sightware-regression-")
os.environ["VALTIX_DATA_DIR"] = _TEST_DATA.name
os.environ["SIGHTWARE_LOG_DIR"] = str(Path(_TEST_DATA.name) / "logs")
os.environ["DATA_SOURCE"] = "demo"
os.environ["RIOT_API_KEY"] = ""
os.environ["VALTIX_QUIET"] = "1"


def check(name: str, condition: bool, detail: str = "") -> None:
    if not condition:
        raise AssertionError(f"{name}: {detail or 'failed'}")
    print(f"[OK] {name}")


def check_future_store(module: str, filename: str, version: int) -> None:
    with tempfile.TemporaryDirectory(prefix="sightware-future-store-") as data_dir:
        path = Path(data_dir, filename)
        original = json.dumps({"version": version, "accounts": {"keep": {"sentinel": "preserve"}}}).encode()
        path.write_bytes(original)
        code = f"""
import sys, os
sys.path.insert(0, {str(ROOT)!r})
sys.path.insert(0, {str(BACKEND)!r})
import {module}
if {module!r} == 'match_meta':
    {module}.update('test-puuid', 'match-id', {{'note': 'new note'}})
"""
        env = os.environ.copy()
        env["VALTIX_DATA_DIR"] = data_dir
        env["SIGHTWARE_LOG_DIR"] = str(Path(data_dir, "logs"))
        subprocess.run([sys.executable, "-I", "-c", code], check=True,
                       env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        check(f"future {module} schema preserved", path.read_bytes() == original)


def check_corrupt_match_meta() -> None:
    with tempfile.TemporaryDirectory(prefix="sightware-corrupt-meta-") as data_dir:
        path = Path(data_dir, "match_meta.json")
        original = b"{not valid json"
        path.write_bytes(original)
        code = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
sys.path.insert(0, {str(BACKEND)!r})
import match_meta
match_meta.update('test-puuid', 'match-id', {{'note': 'recovered'}})
"""
        env = os.environ.copy()
        env["VALTIX_DATA_DIR"] = data_dir
        env["SIGHTWARE_LOG_DIR"] = str(Path(data_dir, "logs"))
        subprocess.run([sys.executable, "-I", "-c", code], check=True,
                       env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        quarantined = list(Path(data_dir).glob("match_meta.json.unreadable-*"))
        check("corrupt match metadata retained for recovery",
              len(quarantined) == 1 and quarantined[0].read_bytes() == original)
        check("new match metadata saved after quarantine",
              json.loads(path.read_text(encoding="utf-8"))["accounts"]["test-puuid"]["match-id"]["note"] == "recovered")


def check_symlink_update_target() -> None:
    import gui.update_check as update_check
    with tempfile.TemporaryDirectory(prefix="sightware-update-root-") as root_dir, \
            tempfile.TemporaryDirectory(prefix="sightware-update-outside-") as outside_dir:
        root = Path(root_dir)
        outside = Path(outside_dir)
        (outside / "probe.py").write_text("user file", encoding="utf-8")
        try:
            (root / "gui").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            print("[SKIP] symlink update-target regression (symlink creation unavailable)")
            return
        old_root = update_check.APP_ROOT
        update_check.APP_ROOT = root
        try:
            try:
                update_check._safe_update_target(Path("gui/probe.py"))
            except ValueError:
                refused = True
            else:
                refused = False
            check("updater refuses symlinked destination ancestors",
                  refused and (outside / "probe.py").read_text(encoding="utf-8") == "user file")
        finally:
            update_check.APP_ROOT = old_root


def check_assistant_pending_restart() -> None:
    import assistant
    old_get = assistant.settings.get
    old_auth = assistant._get_auth
    entered = threading.Event()
    release = threading.Event()
    restarted = threading.Event()
    call_lock = threading.Lock()
    calls = {"count": 0}

    class Auth:
        def local_get(self, _path):
            with call_lock:
                calls["count"] += 1
                current = calls["count"]
            if current == 1:
                entered.set()
                release.wait(8)
            else:
                restarted.set()
            return {"presences": []}

    try:
        assistant.settings.get = lambda key, default=None: True if key == "assistantEnabled" else default
        assistant._get_auth = lambda: Auth()
        assistant.stop()
        assistant.start()
        check("assistant poll entered before stop", entered.wait(2))
        assistant.stop()
        assistant.start()  # must queue a replacement without blocking on the old poll
        release.set()
        check("assistant restart request survives a slow retiring worker", restarted.wait(4))
    finally:
        release.set()
        assistant.stop()
        assistant.settings.get = old_get
        assistant._get_auth = old_auth


def check_display_recovery() -> None:
    from types import SimpleNamespace
    from gui.tabs.display_tab import DisplayTab
    import gui.tabs.display_tab as display_tab

    class Widget:
        def __init__(self):
            self.values = {}
        def configure(self, **kwargs):
            self.values.update(kwargs)
        def set(self, value):
            self.values["value"] = value

    class Display:
        devices = [{"name": "DISPLAY2", "label": "Monitor 2"}]
        device = "DISPLAY2"
        current = (1920, 1080, 60)
        def __init__(self):
            self.mode_calls = []
        def set_mode(self, mode, device_name=None, **_kwargs):
            self.mode_calls.append((mode, device_name))
            return 0
        def refresh(self, device):
            self.refreshed = device

    display = Display()
    tab = SimpleNamespace(
        _pending_mode=(1920, 1080, 60), _pending_device="DISPLAY2",
        _pending_previous_mode=(1280, 720, 60), _revert_job="timer",
        keep_btn=Widget(), mode_status=Widget(), display=display,
        device_cb=Widget(), _fill_modes=lambda: None, _update_chips=lambda: None,
    )
    DisplayTab._auto_revert(tab)
    check("display rollback targets original monitor and mode",
          display.mode_calls == [((1280, 720, 60), "DISPLAY2")]
          and display.refreshed == "DISPLAY2")

    failed_display = Display()
    failed_display.set_mode = lambda mode, test=False, **_kwargs: (
        0 if test else -1)
    tab = SimpleNamespace(
        _selected_profile=lambda: "test", display=failed_display,
        _dvc=None, _sat=None, _fill_modes=lambda: None, _update_chips=lambda: None,
        _start_revert_countdown=lambda *_args: (_ for _ in ()).throw(
            AssertionError("failed mode must not start confirmation countdown")),
    )
    original_profiles = display_tab.deng.read_profiles
    original_showerror = display_tab.messagebox.showerror
    try:
        display_tab.deng.read_profiles = lambda: {
            "test": {"monitor_device": "DISPLAY2", "resolution": [1280, 720, 60]}}
        display_tab.messagebox.showerror = lambda *_args: None
        DisplayTab._apply_profile(tab)
    finally:
        display_tab.deng.read_profiles = original_profiles
        display_tab.messagebox.showerror = original_showerror
    check("failed profile mode does not start revert countdown", True)


def check_atomic_json_writes() -> None:
    import crosshair_store
    import display_engine

    def assert_failed_write_preserves_file(label, target, module, writer):
        original = b'{"previous": true}'
        target.write_bytes(original)
        replace = module.os.replace

        def fail_replace(_source, _destination):
            raise OSError("simulated atomic replacement failure")

        module.os.replace = fail_replace
        try:
            try:
                writer()
            except OSError:
                failed = True
            else:
                failed = False
        finally:
            module.os.replace = replace

        check(f"{label} keeps previous data when replacement fails",
              failed and target.read_bytes() == original)
        leftovers = list(target.parent.glob("*.tmp")) + list(target.parent.glob(".*.tmp"))
        check(f"{label} removes temporary files after failure", not leftovers)

    with tempfile.TemporaryDirectory(prefix="sightware-atomic-json-") as temp_dir:
        crosshair_path = Path(temp_dir, "crosshair.json")
        assert_failed_write_preserves_file(
            "crosshair store", crosshair_path, crosshair_store,
            lambda: crosshair_store._write(str(crosshair_path), {"new": True}))
        crosshair_store._write(str(crosshair_path), {"saved": True})
        check("crosshair store writes valid replacement",
              json.loads(crosshair_path.read_text(encoding="utf-8")) == {"saved": True})

        display_path = Path(temp_dir, "display-profiles.json")
        previous_profiles_path = display_engine._PROFILES
        display_engine._PROFILES = str(display_path)
        try:
            assert_failed_write_preserves_file(
                "display profile store", display_path, display_engine,
                lambda: display_engine._write_profiles_raw({"new": True}))
            display_engine._write_profiles_raw({"saved": True})
            check("display profile store writes valid replacement",
                  json.loads(display_path.read_text(encoding="utf-8")) == {"saved": True})
        finally:
            display_engine._PROFILES = previous_profiles_path


def check_architecture_helpers() -> None:
    import queue
    from unittest import mock
    from ttl_cache import TTLCache
    from gui.task_runner import RequestGate, TaskRunner
    import encounter_notes

    cache = TTLCache(default_ttl=1.0, max_entries=2)
    cache.set("one", {"value": 1})
    check("TTL cache returns live values", cache.get("one") == {"value": 1})
    cache.set("two", 2)
    cache.set("three", 3)
    check("TTL cache enforces its size bound",
          cache.get("one") is None and len(cache) == 2)
    expiring = TTLCache(default_ttl=0.03, max_entries=2)
    expiring.set("short-lived", "value")
    time.sleep(0.04)
    check("TTL cache expires entries", expiring.get("short-lived") is None)

    gate = RequestGate()
    stale = gate.next()
    current = gate.next()
    check("request gate rejects stale results",
          not gate.is_current(stale) and gate.is_current(current))

    posted = queue.Queue()
    runner = TaskRunner(posted.put, workers=1, max_pending=2)
    completed = []
    try:
        future = runner.submit(lambda: 42, completed.append)
        check("task runner accepts background work", future is not None)
        callback = posted.get(timeout=3)
        callback()
        check("task runner marshals successful results", completed == [42])

        errors = []
        future = runner.submit(
            lambda: (_ for _ in ()).throw(ValueError("expected test error")),
            lambda _value: None, errors.append)
        check("task runner reports worker exceptions", future is not None)
        callback = posted.get(timeout=3)
        callback()
        check("task runner returns errors to the UI callback",
              len(errors) == 1 and "expected test error" in errors[0])
    finally:
        runner.shutdown()
    check("task runner rejects work after shutdown",
          runner.submit(lambda: None, lambda _value: None) is None)

    original_dir, original_path = encounter_notes._DATA_DIR, encounter_notes._PATH
    original_legacy, original_store = encounter_notes._LEGACY_PATH, dict(encounter_notes._STORE)
    try:
        with tempfile.TemporaryDirectory(prefix="sightware-encounter-notes-") as temp_dir:
            encounter_notes._DATA_DIR = Path(temp_dir)
            encounter_notes._PATH = Path(temp_dir, "encounter-notes.json")
            encounter_notes._LEGACY_PATH = Path(temp_dir, "missing-legacy.json")
            encounter_notes._STORE.clear()
            check("encounter notes save and normalize keys",
                  encounter_notes.set_note(" TEST-PUUID ", "  remember player  ")
                  and encounter_notes.get("test-puuid") == "remember player")
            check("encounter notes reload from persisted JSON",
                  encounter_notes._read(encounter_notes._PATH).get("test-puuid")
                  == "remember player")
            with mock.patch("encounter_notes.os.replace",
                            side_effect=OSError("simulated replace failure")):
                saved = encounter_notes.set_note("test-puuid", "replacement")
            check("failed encounter-note save preserves prior note",
                  not saved and encounter_notes.get("test-puuid") == "remember player")
    finally:
        encounter_notes._DATA_DIR, encounter_notes._PATH = original_dir, original_path
        encounter_notes._LEGACY_PATH = original_legacy
        encounter_notes._STORE.clear()
        encounter_notes._STORE.update(original_store)


def check_ui_navigation_helpers() -> None:
    from gui.navigation import move_selection, valid_window_geometry

    check("palette navigation starts at first result",
          move_selection(None, 4, 1) == 0)
    check("palette navigation starts at last result when moving up",
          move_selection(None, 4, -1) == 3)
    check("palette navigation advances from current selection",
          move_selection(1, 4, 1) == 2)
    check("palette navigation clamps at final result",
          move_selection(3, 4, 1) == 3)
    check("palette navigation clamps at first result",
          move_selection(0, 4, -1) == 0)
    check("palette navigation handles empty results",
          move_selection(None, 0, 1) is None)
    check("window geometry accepts a normal Tk geometry string",
          valid_window_geometry("1280x800+20+40"))
    check("window geometry accepts negative monitor coordinates",
          valid_window_geometry("1280x800-1920+0"))
    check("window geometry rejects malformed or oversized settings",
          not valid_window_geometry("99999x800+0+0")
          and not valid_window_geometry("not-a-geometry"))


def check_image_cache_resource_limits() -> None:
    from gui.widgets import ImageCache

    with tempfile.TemporaryDirectory(prefix="sightware-image-cache-") as cache_dir:
        cache = ImageCache(object(), cache_dir, load_art_fn=lambda: True)
        started = threading.Event()
        release = threading.Event()
        active_lock = threading.Lock()
        active = 0
        peak_active = 0

        def blocked_download(url, _path):
            nonlocal active, peak_active
            with active_lock:
                active += 1
                peak_active = max(peak_active, active)
            started.set()
            try:
                release.wait(5)
            finally:
                with active_lock:
                    active -= 1
                with cache._lock:
                    cache._inflight.discard(url)

        cache._download = blocked_download
        urls = [
            f"https://media.valorant-api.com/agents/{index:032x}/displayicon.png"
            for index in range(cache.MAX_PENDING_DOWNLOADS + 6)
        ]
        for url in urls:
            cache.get(url)
        check("image cache download workers are bounded",
              started.wait(2)
              and cache.diagnostics()["download_workers"] == 3)
        check("image cache pending work has a fixed upper bound",
              cache.diagnostics()["inflight_downloads"]
              == cache.MAX_PENDING_DOWNLOADS == 24)
        cache.shutdown()
        release.set()
        deadline = time.monotonic() + 6
        while cache.diagnostics()["inflight_downloads"] and time.monotonic() < deadline:
            time.sleep(0.02)
        check("image cache never exceeds its worker limit",
              peak_active <= cache.MAX_DOWNLOAD_WORKERS)
        check("image cache cancels queued downloads on shutdown",
              cache.diagnostics()["closed"]
              and cache.diagnostics()["inflight_downloads"] == 0)
        check("image cache rejects work after shutdown",
              cache.get(urls[0]) is None)


def check_cancelled_core_job_cleanup() -> None:
    from concurrent.futures import ThreadPoolExecutor
    from gui.core import AppCore

    core = object.__new__(AppCore)
    core._background_lock = threading.Lock()
    core._background_closed = False
    core._background_pool = ThreadPoolExecutor(max_workers=1)
    started = threading.Event()
    release = threading.Event()
    active = core._submit_background(lambda: (started.set(), release.wait(5)))
    check("core service worker starts", started.wait(2))

    reserved = {"queued"}
    queued = core._submit_background(
        lambda: None, on_cancel=lambda: reserved.discard("queued"))
    with core._background_lock:
        core._background_closed = True
    core._background_pool.shutdown(wait=False, cancel_futures=True)
    check("cancelled queued service job releases its reservation",
          queued is not None and queued.cancelled() and not reserved)
    release.set()
    if active is not None:
        active.result(timeout=3)


def check_encounter_backfill_backoff() -> None:
    from gui.core import AppCore
    import live_match

    owner = "regression-encounter-backfill"
    calls = {"count": 0}

    class FailedCareer:
        def __init__(self, _auth):
            self.self_puuid = owner
        def player_career(self, _owner, count=20):
            calls["count"] += 1
            raise RuntimeError("simulated temporary Riot failure")

    core = object.__new__(AppCore)
    core._encounter_backfill_at = {}
    core._live_enabled = lambda: True
    core._history_enabled = lambda: True
    core._new_auth = lambda: object()
    original_live_match = live_match.LiveMatch
    try:
        live_match.LiveMatch = FailedCareer
        core._refresh_encounter_history(owner)
        first_stamp = core._encounter_backfill_at.get(owner)
        core._refresh_encounter_history(owner)
    finally:
        live_match.LiveMatch = original_live_match
    check("failed encounter backfill does not immediately retry",
          calls["count"] == 1 and first_stamp is not None
          and time.time() - first_stamp < 5)


def check_history_enrichment_backoff() -> None:
    from types import SimpleNamespace
    import history

    puuid = "regression-enrichment-backoff"
    history._enrich_at.pop(puuid, None)
    history.record({"matchId": "enrich-fail-1", "ts": int(time.time()),
                    "map": "Ascent"}, puuid=puuid, source="backfill")

    class Auth:
        calls = 0
        def pd_get(self, _endpoint):
            self.calls += 1
            return {}

    auth = Auth()
    live = SimpleNamespace(auth=auth, _career_match=lambda *_args: None)
    history.enrich(live, puuid, limit=1)
    first_calls = auth.calls
    first_stamp = history._enrich_at.get(puuid)
    history.enrich(live, puuid, limit=1)
    check("failed history enrichment receives a retry backoff",
          first_calls == 1 and auth.calls == 1
          and first_stamp is not None
          and time.time() - first_stamp < 5)


def main() -> None:
    check_ui_navigation_helpers()
    check_image_cache_resource_limits()
    check_cancelled_core_job_cleanup()
    check_encounter_backfill_backoff()
    check_history_enrichment_backoff()
    check_atomic_json_writes()
    check_architecture_helpers()
    check_future_store("history", "rr_history.json", 99)
    check_future_store("encounter_log", "encounters.json", 99)
    check_future_store("session_tracker", "sessions.json", 99)
    check_future_store("match_meta", "match_meta.json", 99)
    check_corrupt_match_meta()
    check_symlink_update_target()

    import crosshair_codes
    for code in ("0;P;c;nan;0t;1;0l;3;0a;1", "0;P;c;inf;0t;1;0l;3;0a;1"):
        config, _summary = crosshair_codes.decode_with_info(code)
        check("non-finite crosshair share code handled", isinstance(config, dict))

    import crosshair_render
    check("negative monitor origins use signed Tk offsets",
          crosshair_render.geometry_string(1920, 1080, -1920, -1080)
          == "1920x1080-1920-1080")
    class Canvas:
        def __init__(self):
            self.arcs = []
            self.rectangles = []
        def create_arc(self, *args, **kwargs):
            self.arcs.append((args, kwargs))
        def create_oval(self, *args, **kwargs):
            pass
        def create_rectangle(self, *args, **kwargs):
            self.rectangles.append((args, kwargs))
    original_vector = crosshair_render.make_vector_photo
    try:
        crosshair_render.make_vector_photo = lambda _cfg: None
        canvas = Canvas()
        crosshair_render.draw_crosshair(canvas, 20, 20, {
            "crosshair": {"style": "arc", "gap": 6, "thickness": 2,
                          "arcSweep": 180, "tint": "#FFFFFFFF",
                          "outline": {"thickness": 0}, "dot": {"size": 0}}
        })
        check("arc uses real canvas arc fallback", len(canvas.arcs) == 1)
        check("arc fallback avoids cross-shaped rectangles", not canvas.rectangles)
    finally:
        crosshair_render.make_vector_photo = original_vector

    import crosshair_store
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="sightware-png-") as tmp:
        invalid_png = Path(tmp, "not-really.png")
        invalid_png.write_bytes(b"not a PNG")
        valid_png = Path(tmp, "valid.png")
        Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(valid_png, "PNG")
        imported = crosshair_store.import_pngs([str(invalid_png), str(valid_png)])
        check("only verified PNG files import", imported == 1)

        too_many = Path(tmp, "too-many.zip")
        with zipfile.ZipFile(too_many, "w") as zf:
            for index in range(205):
                zf.writestr(f"library/folder-{index}/", "")
            zf.writestr("library/valid.json", json.dumps({"crosshair": {"style": "cross"}}))
        result = crosshair_store.import_pack(str(too_many))
        check("preset archive directory entries are bounded",
              bool(result.get("error")) and result["presets"] == 0)

        bad_schema = Path(tmp, "bad-schema.zip")
        with zipfile.ZipFile(bad_schema, "w") as zf:
            zf.writestr("library/bad.json", json.dumps({"crosshair": []}))
        result = crosshair_store.import_pack(str(bad_schema))
        check("malformed nested preset structure is rejected",
              bool(result.get("error")) and result["presets"] == 0)

        too_large = Path(tmp, "too-large.zip")
        with too_large.open("wb") as fh:
            fh.truncate(20 * 1024 * 1024 + 1)
        result = crosshair_store.import_pack(str(too_large))
        check("compressed preset archive size is bounded", bool(result.get("error")))

    import vconstants
    check("source application version matches canonical VERSION file",
          vconstants.APP_VERSION == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
          == "5.0.0")
    with tempfile.TemporaryDirectory(prefix="sightware-version-") as bundle_dir:
        Path(bundle_dir, "VERSION").write_text("5.0.0\n", encoding="utf-8")
        old_frozen = getattr(vconstants.sys, "frozen", None)
        old_meipass = getattr(vconstants.sys, "_MEIPASS", None)
        try:
            vconstants.sys.frozen = True
            vconstants.sys._MEIPASS = bundle_dir
            check("frozen version read from bundle", vconstants._read_version() == "5.0.0")
        finally:
            if old_frozen is None:
                delattr(vconstants.sys, "frozen")
            else:
                vconstants.sys.frozen = old_frozen
            if old_meipass is None:
                delattr(vconstants.sys, "_MEIPASS")
            else:
                vconstants.sys._MEIPASS = old_meipass

    import display_engine
    from types import SimpleNamespace
    dvc = object.__new__(display_engine.NvidiaDVC)
    dvc.device_name = "DISPLAY1"
    dvc.display_handle = object()
    dvc.original_levels = {"DISPLAY1": 50}
    dvc.original_infos = {}
    dvc.modified = {"DISPLAY1"}
    dvc.last_applied = {"DISPLAY1": 65}
    dvc.read = lambda: SimpleNamespace(currentLevel=80)
    dvc.select_display = lambda device: setattr(dvc, "device_name", device)
    dvc.set = lambda _level: (_ for _ in ()).throw(AssertionError("must not overwrite external value"))
    try:
        dvc.restore()
        check("external NVIDIA change preserved", False, "restore should report conflict")
    except OSError as exc:
        check("external NVIDIA change preserved", "changed externally" in str(exc))
    check("external NVIDIA change relinquishes ownership", "DISPLAY1" not in dvc.modified)

    import assistant
    old_get = assistant.settings.get
    old_auth = assistant._get_auth
    old_preferred = assistant.preferred_for_map
    import history
    import pick_advisor
    old_history_payload = history.payload
    old_recommend = pick_advisor.recommend
    try:
        private = base64.b64encode(json.dumps({
            "matchPresenceData": {"sessionLoopState": "PREGAME"}
        }).encode()).decode()
        class Auth:
            puuid = "assistant-test-puuid"
            def local_get(self, _path):
                return {"presences": [{"puuid": self.puuid,
                                       "product": "valorant", "private": private}]}
            def glz_get(self, path):
                return {"MatchID": "match"} if path.endswith("/players/" + self.puuid) else {"MapID": "Ascent"}
        assistant.settings.get = lambda key, default=None: True if key == "assistantEnabled" else default
        assistant._get_auth = lambda: Auth()
        assistant.preferred_for_map = lambda _map: "Jett"
        history.payload = lambda _puuid: {"points": []}
        pick_advisor.recommend = lambda _points: {"agent": "Sage"}
        with assistant._LIFECYCLE_LOCK:
            assistant._RUN_ID += 1
            run_id = assistant._RUN_ID
            assistant._STOP.clear()
        assistant._observe_once(run_id)
        status = assistant.status()
        check("assistant retains independent stats recommendation",
              status.get("preferred") == "Jett" and status.get("rec") == "Sage")
        assistant.stop()
        assistant._publish(run_id, observing=True)
        check("stale assistant worker cannot publish", assistant.status().get("observing") is False)
    finally:
        assistant.stop()
        assistant.settings.get = old_get
        assistant._get_auth = old_auth
        assistant.preferred_for_map = old_preferred
        history.payload = old_history_payload
        pick_advisor.recommend = old_recommend

    check_assistant_pending_restart()
    check_display_recovery()

    print("All regression checks passed.")


if __name__ == "__main__":
    main()
