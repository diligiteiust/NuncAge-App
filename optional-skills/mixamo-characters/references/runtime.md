# Runtime (Three.js)

Copy `runtime/` into the project. It needs only `three`, and TypeScript with `resolveJsonModule`.

```ts
import { Character } from "./character";
const julian = await Character.load("/characters/julian", {
  rest: "/moves/neutral-idle.fbx",
  walk: "/moves/standard-walk.fbx",
  wave: "/moves/waving.fbx",
});
scene.add(julian.root, new THREE.AmbientLight(0xffffff, 2.2), sun);   // sun: DirectionalLight, 1.2
julian.play("rest");
// each frame
julian.update(seconds, loudness);     // loudness 0…1 of the voice moves the mouth
julian.play("walk");                  // fades over in 0.3 s
julian.feel("happy");                 // null goes back to the painted face
```

| File | What it does |
| --- | --- |
| `character.ts` | Loads one character and its moves. Start here and extend it |
| `moves.ts` | `fitMoves` converts Mixamo clips for a body with other proportions and another resting pose. `mixamoBones` finds bones by name |
| `skeleton.json` | Places and turns of Mixamo's bones in the T-pose. Made once with `scripts/skeleton.mjs` |
| `face.ts` | Draws eyes and mouths from `face.webp` over the painted face, inside the material's shader. Feelings, blinking, speaking |
| `blink.ts` | When to blink |

Good to know:
- **Model units are meters, y is up, the character looks to +z**, and stands on y = 0.
- Walking happens on the spot. The program moves `root`. Match the speed to the clip, or the feet slide.
- Loading converts every clip. With many clips and characters, load the ones that aren't needed at once later.
- For a move that jumps or climbs, give `fitMoves` a lift ("above", "all", "stay") as its last argument. It takes the way up out of the clip and returns
  it in `lifts`, so the program can move the picture. `liftAt` reads it.
- VRM characters work with the same clips: build the bone map from the VRM names (`leftUpperArm` → `LeftArm`, `leftIndexProximal` →
  `LeftHandIndex1`, …) and pass it to `fitMoves`.
- **Other engines:** `body.glb` is an ordinary skinned GLB with Mixamo's bone names, so Unity, Unreal and Godot can use their own retargeting.
  The expressions are a second texture there: a sheet of 4 x 4 tiles, order as in `face.ts`. This path is not tested.
