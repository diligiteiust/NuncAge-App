---
name: mixamo-characters
description: >-
  Make finished 3D characters from a text description on this Mac, without manual 3D work: picture, 3D model, Mixamo skeleton,
  a face with expressions and lip movement, and playing Mixamo animations in Three.js, with AssetFurnace, FLUX and Blender scripts.
  Use when the user wants to create, redraw, rig, repair or animate a 3D character, avatar or NPC for an app or a game, make
  Mixamo FBX animations play on their own model, fit clothes to it, or make weapons and props for it. Also when such a character
  has broken fingers, a torn neck, empty eyes, plastic-looking hair, or moves that look twisted.
---
# 3D characters with Mixamo animations

From one paragraph of text to a light GLB (about 1.6 MB, 20,000 to 50,000 triangles, one 2048 texture) that plays every Mixamo animation,
blinks, shows feelings and moves its mouth. Seven characters were made this way, from a slim android to a dwarf and a wolf man.

**The idea:** every character gets the same skeleton with Mixamo's bone names. Then each move works on each character, and new
characters or moves cost nothing extra. Nearly all trouble comes from three places: **fingers, neck, and eyes**. Look at them
after every step, because a mistake that is let through costs the 20 to 30 minutes of the steps after it.

`<skill>` below is this folder. The scripts explain themselves: read the text at the top of one before using it.

## Before you start
- **An Apple silicon Mac.** The whole way was only tested there. AssetFurnace recommends 32 GB of memory, and its models need
  20 to 30 GB of disk space.
- **AssetFurnace**, free and open source (https://assetfurnace.com). The user installs it and, in its *Setup & Status*, adds the 3D
  engine **Pixal3D**, the picture engine **FLUX.2 klein**, and the rigging tool. Its studio must be running. `ASSETFURNACE` is its
  folder (normally `~/image-to-3dlab`). Check: `$ASSETFURNACE/.venv/bin/python <skill>/scripts/furnace.py state` lists `pixal3d` and
  `flux`. It was tested with version 0.7.0. Never change its files, and don't restart the user's studio.
- **Blender** as `blender` on the command line, `python3` with Pillow, numpy and scipy, and Node with `three` and `vite` for the viewer.
- **Mixamo animations** as FBX. Only the user can download them from mixamo.com, free with their Adobe account: *FBX Binary, Without Skin,
  30 fps*, and "In Place" for walking. Ask which folder they are in, and which moves they want. At least one for standing and one for walking.
  With many files, `node scripts/moves.mjs <project with three> <folder> > moves.csv` lists the length of each, how far the hips travel, how
  low they get (standing is about 1, sitting 0.5, lying 0.1), and whether it loops.
- **Once: `runtime/skeleton.json`.** It isn't included. The user downloads the character "Y Bot" from mixamo.com, without a move, in the
  T-pose, with skin. Then: `node scripts/skeleton.mjs <project with three> "Y Bot.fbx" runtime/skeleton.json` (118 bones).
- Say what is missing and let the user install or download it. Don't do either without asking.
- One folder for each character, outside the repository. The files between the steps are large (30 MB and more).
- The GPU does one job at a time. `furnace.py` waits for its turn. Run long steps in the background, and do the Blender steps of
  other characters meanwhile. Set `PYTHONDONTWRITEBYTECODE=1`.
- **Ask the user before the first character:** who it is, the style, and where it will be shown. Show them one finished character before
  making a whole cast.

Licenses matter if it will be sold: see [references/licenses.md](references/licenses.md). In short: **draw with FLUX.2 klein, not with
Qwen-Image**, and never pass on the raw Mixamo files.

## The steps

Times are from an Apple silicon Mac. **Look at** means: open the picture yourself before you go on.

| | Step | Command | Time | Look at |
| --- | --- | --- | --- | --- |
| 1 | Picture of the front | `furnace.py draw` with 3 or 4 seeds | 1–2 min each | Likeness, whole body, feet |
| 2 | Arms out, hands flat | `furnace.py edit` with the pose text | 2–3 min | Five separate fingers on each hand |
| 3 | Picture of the back | `furnace.py back`, then `backs.py` | 2–3 min | Backs of the hands, same outline |
| 4 | Raw 3D model | `furnace.py shape` with 2 seeds | 3 min each | Fingers again, from front and back |
| 5 | Colors and a sharp head | `furnace.py finish` | 15 min | Face, neck |
| 6 | Clean neck | `neck.py`, then only what is needed | seconds | Neck from all sides |
| 7 | Skeleton and light body | `body.sh` | 2–10 min | "missing []" |
| 8 | Clean face | `furnace.py edit`, then `prepare.py` again | 5 min | Eyes from the side |
| 9 | Expressions | `faces.py`, `sheet.py` | seconds | All 14 drawings |
| 10 | Finer hair | `strands.py` (optional) | 10 min | Color, seams between the views |
| 11 | Test with moves | viewer | seconds | Walking, turning the head, a large move |

The texts for steps 1, 2, 3, 8 and 10 are in [references/prompts.md](references/prompts.md). **Use them nearly word for word**, they were
found by many tries. When something looks wrong, look in [references/problems.md](references/problems.md) first.

```bash
export ASSETFURNACE=~/image-to-3dlab; P=$ASSETFURNACE/.venv/bin/python; T=<skill>/scripts; C=<work folder>/julian; export PYTHONDONTWRITEBYTECODE=1
b() { blender -b --factory-startup -P $T/$1.py -- ${@:2} 2>&1 | grep -E "MODEL|SHELL|BONES|PLUG|EYES|PAINT|STRANDS|rror|line "; }

# 1  The front. Pick the best seed.
$P $T/furnace.py draw julian $C/prompt.txt $C 1 2 3 4
# 2  The pose: arms 45 degrees down, away from the body, palms to the front
$P $T/furnace.py edit $C/front4-picture.png $C/pose.png "$(cat pose.txt)" 1 2
# 3  The back. The two points are the wrists in the front picture, in pixels.
$P $T/furnace.py back julian-back $C/pose1.png $C "<back text>" 6
$P $T/backs.py $C/pose1.png $C/look6-back.png $C 212,417 822,417 --body 230       # writes front60.png and back60.png
# 4  The raw model
$P $T/furnace.py shape $C/front60.png,$C/back60.png $C 6 8
# 5  Height in meters, triangles
$P $T/furnace.py finish $C/shape6.json $C 1.82 40000                             # writes finish-finished.glb
# 6  Cut off the first head at the collar. See problems.md for skin.py, plug.py, collar.py and others.
b neck $C/finish-finished.glb $C/joined.glb 1.55
# 7  The face frame is "lower edge,size" of a square around the head, in meters
zsh $T/body.sh $C 1.575,0.25                                                     # prints: MODEL face x bottom size
# 8  Retouch face.png without moving anything, then paint it back on
$P $T/furnace.py edit $C/face.png $C/faceedit.png "<face text>" 1 2
cp $C/faceedit2.png $C/face-clean.png
b prepare $C/shell.glb $C/named.glb $C/body.glb 50000 $C/face2.png - - 1.575,0.25 $C/face-clean.png
# 9  places.json says where eyes, brows and mouth are, in pixels of face2.png
python3 $T/faces.py $C/face2.png $C/places.json $C/face.webp && python3 $T/sheet.py $C/face2.png $C/face.webp $C/sheet.png
```

Pictures of any step without an app: `look.py` (front, both sides, back). Make one sheet out of several pictures and look at that.

**The result** is a folder with three files, which `runtime/character.ts` loads:
- `body.glb` and `face.webp`
- `character.json` with `{"face": {"x": …, "y": …, "size": …}}`, the three numbers after `MODEL face`

## Playing it
Copy `runtime/` into the project (TypeScript, Three.js, no other packages) and read
[references/runtime.md](references/runtime.md). **Don't put a Mixamo clip straight onto the model:** its resting pose is not Mixamo's
T-pose, so arms and fingers would twist. `moves.ts` converts each clip once while loading.

## Checking
Start the viewer as described at the top of `viewer/vite.config.mjs`, and look at each character:
1. standing, from the front, the side and the back,
2. the face from the front **and 35 degrees to the side**, where empty eyes and torn necks show,
3. walking, stretching the neck, and one large move, as a strip of moments.

Show the user pictures, not only words. If there is an older version, put both side by side in the same pose. Name the flaws you
still see. A rendered picture is not proof that it works in the user's app, so look there as well.

## More
- Clothes that can be changed, weapons, and props: [references/clothes-and-gear.md](references/clothes-and-gear.md)
- If AssetFurnace isn't there, a rigged GLB from another tool, such as Meshy, can go into `prepare.py`. Everything after it works the same.
- When you solve a new problem, add it to `references/problems.md` and put the script here, so your next project has it too.
