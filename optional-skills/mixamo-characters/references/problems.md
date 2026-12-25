# Problems and what solved them

Scripts are in `scripts/`. Run neck repairs on the output of `finish`, before the skeleton: finish → neck → repairs → `joined.glb`.

## Fingers
| What you see | Why | What to do |
| --- | --- | --- |
| Two rows of fingers, or six | Both pictures show palms, or the two outlines differ by a few pixels | `backs.py`. It gives the back the outline of the front and draws the backs of the hands |
| Fingers grown together | Not spread enough in the picture | Do the pose step again. `furnace.py brush` draws only the hands again |
| An extra tip or a lump | Bad luck | Another seed of `shape`. Make two and choose |
| A second thumb on a good model | | `graft.py` puts another character's hands on |
| Fewer than 52 bones | The skeleton tool draws lots | `body.sh` tries six times. After that `hands.py` finds the fingers by their shape |

22 bones are the body, 15 each hand. "BONES … missing []" means complete.

`hands.py` can say "4 fingers found" on good hands. If the skeleton already has all bones, ignore that and don't use it.

## Neck and collar
`finish` builds the head a second time and puts it on the body. Rests of the first head stay below it.
| What you see | What to do |
| --- | --- |
| A second skin or chin around the neck | `neck.py` at the edge of the collar |
| The new head brings a torn collar of its own | `neck.py` with "lowest", so that the shirt's own collar stays |
| Neck in another color, often pink | `skin.py` for open shirts, `collar.py` for shirts with a collar |
| Hole or dark slit at the throat | `plug.py`. Twice if needed. A share of 60 to 85 |
| Bits of bare skin on a collar | `chips.py` |
| The body is good, the head isn't | `head.py` takes the head of another build |

## Eyes and face
- **Good from the front, empty or gray from the side:** the sockets are holes. `paint.py` on `shell.glb`, then `eyes.py`, then `prepare.py`
  with the clean face. `eyes.py` sets a curved, painted eye into each socket.
- **Lines or old colors beside the eyes or under the bangs** after the clean face was painted on: `prepare.py` skips places with something
  in front of them. Give the face frame a third number, such as `1.41,0.3,0.02`. Not more than 0.02, or the back of the hair gets skin.
- **The face is blurred:** the frame is too large. It should just hold the head.
- **Expressions sit wrong:** the boxes in `places.json` are pixels of the 1024 face picture: left, top, right, lower. If you measured in a
  smaller view, multiply. Give thick brows a larger `browThick` (0.17 is normal, 0.38 is thick).
- `places.json` example:
  ```json
  {"eyes": [{"eye": [280,536,428,615], "brow": [246,477,456,541]}, {"eye": [558,532,710,615], "brow": [526,473,738,541]}],
   "mouth": [369,818,632,895], "clearEyes": true, "hair": [80,52,38], "hairRange": 60, "line": [36,24,24], "lip": [168,100,76],
   "browColor": [60,45,40], "browsOverHair": false, "skinGreen": 145, "clearBrows": true, "browRoom": 12, "browThick": 0.38}
  ```
  `hair`, `line`, `lip`, `browColor` are colors. `browsOverHair` is for bangs. `skinGreen` separates skin from everything darker.

## Hair looks like plastic
Usually it isn't the material but the painting: thick smooth clumps with white streaks, and nearly nothing on the sides and the back.
1. Use a matte material (`MeshLambertMaterial`), as `runtime/character.ts` does.
2. Repaint: `strands.py look` → `furnace.py edit` for each of the four pictures → `tint.py` → `strands.py paint` → `recolor.py`.
   Only colors change: skeleton, size and moves stay. See the text at the top of `strands.py`.
   Say in `places.json` what the hair is like: `"strands": {"kind": "red", "low": 1.55}`. Kinds: brown, red, orange, black, navy, silver, and
   fur (`KINDS` in `hair.py`, add your own there). `low` is the height where hair ends, in meters. Give `tint.py` the same kind as its fourth word.
   - Skin shows through at the back of the head: `"gaps": 1.62`, a height just above the ears.
   - Hair color on the ears of a red-haired character: `"ears": [0.245, 1.23, 1.34]`.
   - An animal: `"kind": "fur", "front": -0.06` changes only what is behind the face, with a soft border.
   Short, light beards look like skin and stay as they are. The last number of `tint.py` is the contrast: 1 looks grainy, 0.7 is good.

## Body
| What you see | What to do |
| --- | --- |
| A pouch or a skirt follows the hand | `hang.py` on `named.glb`, before `prepare.py` |
| Boots with thick platforms | `soles.py` |
| Long hair follows the arms | `prepare.py` with the hair color, such as `b45537` |
| Black spots, or an inside skin that shines through | `shell.py` (part of `body.sh`) |

## Moves
- **All moves look the same, or characters lean strangely:** Three.js needs different ids for its objects. Never replace `Math.random`
  with a constant in a test page. Set the time of the action instead.
- **Arms or fingers twisted:** the clip was used without `fitMoves`.
- **Hands inside the hips of broad bodies:** `fitMoves` keeps them out. `BESIDE_THIGH` is the distance.
- **Two characters breathe in step:** start the resting move at a random time.
- **Shifted by some centimeters after a move:** the FBX wasn't "In Place". `fitMoves` can hold it with the lift "stay".

## Work
- Check the outcome of long background jobs by their files, not only by their last line.
- Keep every seed and every step's file until the character is approved. Going back one step is then free.
- FLUX and Pixal3D can fail while a language model holds the memory. `furnace.py state` shows what is running.
