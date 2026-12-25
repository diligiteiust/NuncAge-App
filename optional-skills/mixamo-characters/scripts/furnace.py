"""Makes pictures and models with AssetFurnace on this Mac, through its studio.

<AssetFurnace>/.venv/bin/python scripts/furnace.py state
... furnace.py draw <title> <prompt.txt> <folder> [seed ...]             a picture of 1024 x 1024 for each seed
... furnace.py thing <title> <prompt.txt> <folder> [seed ...]            the same for a weapon or a piece of clothing
... furnace.py solid <title> <front.png> <folder> <height> <faces> [seed ...]   its model, from that one picture
... furnace.py brush <picture in the studio's output folder> <mask.png> <folder> <what goes there> [seed ...]
    draws only the white part of the mask again. This changes the studio's picture, so keep a copy.
... furnace.py edit <picture.png> <out.png> <what to change> [seed ...]  the same picture with a change, such as another pose
... furnace.py back <title> <front.png> <folder> <what to change> [seed ...]   only the back. Check that the hands show their backs:
    if both pictures show palms, the model gets two rows of fingers and no finger bones.
... furnace.py shape <look.json or front.png,back.png> <folder> [seed ...]   the raw model from those two pictures. Look at the hands before going on.
... furnace.py finish <shape.json> <folder> <height> <faces>
    fewer triangles, the colors of the pictures, and a skeleton. The head is built a second time from a close picture, for a
    sharp face. Run neck.py on the finished model after it, then rig.
... furnace.py rig <model.glb> <out.glb> [tries]   only the skeleton, again and again until all fingers have bones

Works on one thing at a time. ASSETFURNACE=<its folder>, normally ~/image-to-3dlab.
"""
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import studio as shop  # noqa: E402

FURNACE = shop.FURNACE
from image_to_3dlab.agent_plan import compose_prompt  # noqa: E402


def run(studio, form, files, folder, name):
    shop.acquire_gpu()
    try:
        made = shop.wait_run(studio, shop.submit(studio, form, files), name)
    finally:
        shop.release_lock()
    print(name, made["status"], made.get("error") or made.get("note") or "", json.dumps(made.get("step_seconds")), flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.json").write_text(json.dumps({"form": form, "run": made}, indent=1))
    for step, path in (made.get("made") or {}).items():
        source = FURNACE / "output" / str(path)
        if source.is_file():
            shutil.copy2(source, folder / f"{name}-{step}{source.suffix}")
            print(" ", folder / f"{name}-{step}{source.suffix}", flush=True)
    return made


def brush(studio, picture, mask, folder, change, *seeds):
    source, folder = FURNACE / "output" / picture, pathlib.Path(folder)
    for seed in seeds or ["1"]:
        shop.acquire_gpu()
        try:
            job = studio.post("api/image/brush", data={"picture": picture, "instruction": change, "seed": seed, "engine": "flux"},
                              files={"mask": shop.upload(mask)})
            while (now := studio.get(f"api/image/{job['job_id']}/status"))["status"] not in ("done", "failed", "error", "cancelled"):
                time.sleep(3)
        finally:
            shop.release_lock()
        print("brush", seed, now["status"], now.get("error") or "", flush=True)
        if now["status"] == "done":
            shutil.copy2(source, folder / f"brush{seed}.png")


def edit(picture, out, change, *seeds):
    """FLUX draws the picture again as asked. The studio has no button for that, so its program is called directly."""
    sys.path.insert(0, str(FURNACE / "viewer"))
    import image_api
    flux, out = image_api.ENGINES["flux"], pathlib.Path(out).resolve()
    for seed in seeds or ["1"]:
        target = out.with_name(f"{out.stem}{seed}.png")
        settings = image_api.clean_settings({"width": 1024, "height": 1024, "seed": int(seed)}, flux)
        command = image_api.build_command(change, settings, target, image_api.resolve_weights(flux),
                                          reference=pathlib.Path(picture).resolve(), engine=flux)
        shop.acquire_gpu()
        try:
            done = subprocess.run(command, capture_output=True, text=True)
        finally:
            shop.release_lock()
        print(target if done.returncode == 0 else done.stderr[-1500:], flush=True)


def bones(path):
    data = path.read_bytes()
    about = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    return len(about["skins"][0]["joints"])


def rig(source, out, tries=6):
    """The skeleton tool draws lots a little, so another try can find what the last one missed."""
    sys.path[:0] = [str(FURNACE / "viewer"), str(FURNACE / "scripts")]
    import autorig_api
    source, out = pathlib.Path(source).resolve(), pathlib.Path(out).resolve()
    best = 0
    for i in range(int(tries)):
        attempt = out.with_name(f"{out.stem}-try.glb")
        for command, folder in autorig_api.rig_commands(source, attempt):
            done = subprocess.run(command, cwd=folder, env=os.environ | autorig_api.rig_ports(), capture_output=True, text=True)
            if done.returncode:
                sys.exit(done.stderr[-1500:])
        found = bones(attempt)
        print("try", i + 1, "bones", found, flush=True)
        if found > best:
            best = found
            attempt.replace(out)
        if found >= 52:  # 22 for the body and 15 for each hand.
            break
    attempt.unlink(missing_ok=True)


def main(command, *args):
    if command == "rig":
        return rig(*args)
    if command == "edit":
        return edit(*args)
    studio = shop.client()
    state = shop.state(studio)
    if command == "state":
        print(json.dumps(state, indent=1))
    if command == "brush":
        brush(studio, *args)
    if command in ("draw", "thing"):
        want = "character" if command == "draw" else "prop"
        title, prompt, folder, *seeds = args
        for seed in seeds or ["1"]:
            form = {
                "title": title, "steps": '["picture"]', "want": want, "made": "{}",
                "prompt": compose_prompt(pathlib.Path(prompt).read_text().strip(), want, state["recipes"], True),
                "picture_engine": "flux",  # FLUX.2 klein 4B, Apache 2.0. The license of Qwen-Image forbids commercial use.
                "picture_settings": json.dumps({"width": 1024, "height": 1024, "steps": 4, "seed": int(seed)}),
            }
            run(studio, form, None, pathlib.Path(folder), f"front{seed}")
    if command == "back":
        title, front, folder, change, *seeds = args
        for seed in seeds or ["1"]:
            form = {
                "title": title, "steps": '["back"]', "want": "character", "made": "{}", "engine": "pixal3d",
                "back_settings": json.dumps({"seed": int(seed), "instruction": change, "engine": "flux"}),
            }
            run(studio, form, {"file": shop.upload(front)}, pathlib.Path(folder), f"look{seed}")
    if command == "solid":
        title, front, folder, height, faces, *seeds = args
        for seed in seeds or ["1"]:
            form = {
                "title": title, "steps": '["model", "finished"]', "want": "prop", "made": "{}", "engine": "pixal3d", "model_seed": seed,
                "finish_settings": json.dumps({"texture_size": 2048, "faces": int(faces), "height_m": float(height), "remesh": True}),
            }
            run(studio, form, {"file": shop.upload(front)}, pathlib.Path(folder), f"solid{seed}")
    if command == "shape":
        look, folder, *seeds = args
        form = {"steps": '["model"]', "want": "character", "engine": "pixal3d"}
        if look.endswith(".json"):
            before = json.loads(pathlib.Path(look).read_text())
            made = {k: before["run"]["made"][k] for k in ("picture", "back")}
            form |= {"title": before["form"]["title"], "made": json.dumps(made)}
            files = None
        else:
            front, back = look.split(",")
            form |= {"title": pathlib.Path(folder).name, "made": "{}"}
            files = {"file": shop.upload(front), "back_file": shop.upload(back)}
        for seed in seeds or ["1"]:
            run(studio, form | {"model_seed": seed}, files, pathlib.Path(folder), f"shape{seed}")
    if command == "finish":
        shape, folder, height, faces = args
        before = json.loads(pathlib.Path(shape).read_text())
        settings = {"texture_size": 4096, "faces": int(faces), "height_m": float(height), "hero": True}
        form = {
            "title": before["form"]["title"], "steps": '["finished", "rigged"]', "want": "character", "engine": "pixal3d",
            "made": json.dumps({k: before["run"]["made"][k] for k in ("picture", "back", "model")}),
            "finish_settings": json.dumps(settings),
        }
        run(studio, form, None, pathlib.Path(folder), "finish")


main(*sys.argv[1:])
