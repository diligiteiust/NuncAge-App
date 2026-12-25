"""Talks to AssetFurnace's studio for furnace.py, and lets only one GPU job run at a time.

ASSETFURNACE=<its folder>, normally ~/image-to-3dlab. GPU_LOCK=<file>, normally one in the folder for temporary files.
"""
import mimetypes
import os
import pathlib
import re
import sys
import tempfile
import time

FURNACE = pathlib.Path(os.environ.get("ASSETFURNACE", pathlib.Path.home() / "image-to-3dlab")).expanduser()
LOCK = pathlib.Path(os.environ.get("GPU_LOCK", pathlib.Path(tempfile.gettempdir()) / "mixamo-characters-gpu.lock")).expanduser()
if not (FURNACE / "image_to_3dlab").is_dir():
    sys.exit(f"AssetFurnace is not in {FURNACE}. Set ASSETFURNACE to its folder.")
sys.path.insert(0, str(FURNACE))


def owner():
    try:
        return int(re.search(r"\d+", LOCK.read_text())[0])
    except (OSError, TypeError):
        return None


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def acquire_gpu():
    said = False
    while True:
        try:
            with open(LOCK, "x") as f:
                f.write(f"PID={os.getpid()}\n")
            return
        except FileExistsError:
            pid = owner()
            if pid and not alive(pid):
                LOCK.unlink(missing_ok=True)
                continue
        if not said:
            print("Waiting for another job on the GPU:", LOCK, flush=True)
            said = True
        time.sleep(5)


def release_lock():
    if owner() == os.getpid():
        LOCK.unlink(missing_ok=True)


def client():
    from image_to_3dlab.mcp_server import Studio
    studio = Studio()
    studio.http.headers["X-AssetFurnace-Client"] = "agent"
    return studio


def state(studio):
    from image_to_3dlab.mcp_server import ready_engines
    catalog = studio.get("api/catalog")
    return {
        "engines": [e["id"] for e in ready_engines(catalog)],
        "picture_engines": [e["id"] for e in catalog.get("picture_engines", []) if e.get("installed")],
        "front_back": bool((catalog.get("front_back") or {}).get("ready")),
        "recipes": studio.get("api/recipes"),
    }


def upload(path):
    path = pathlib.Path(path)
    return path.name, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def submit(studio, form, files):
    """Starts a job. If the studio is making something already, waits and tries again."""
    from image_to_3dlab.mcp_server import StudioError
    while True:
        try:
            return studio.post("api/chains", data=form, files=files)["id"]
        except StudioError as error:
            text = str(error)
            if re.search(r"not installed|isn't installed|needs", text, re.I) or not re.search(r"already|busy|wait for it|running", text, re.I):
                raise
        time.sleep(15)


def wait_run(studio, run, name):
    last = None
    while (now := studio.get(f"api/chains/{run}")).get("status") not in ("done", "error", "cancelled"):
        if now.get("current") != last:
            last = now.get("current")
            print(" ", name, last, flush=True)
        time.sleep(5)
    return now
