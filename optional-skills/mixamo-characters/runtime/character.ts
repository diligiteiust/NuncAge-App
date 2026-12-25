import * as THREE from "three";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Face, type FacePlace, type Feeling } from "./face";
import { fitMoves, mixamoBones, mixamoSkeleton } from "./moves";

/** A finished character: body.glb, face.webp, and character.json with at least { "face": { x, y, size } }. */
export class Character {
  private readonly mixer: THREE.AnimationMixer;
  private current: THREE.AnimationAction | null = null;

  private constructor(
    readonly root: THREE.Object3D,
    private readonly face: Face | null,
    private readonly clips: Record<string, THREE.AnimationClip>,
  ) {
    this.mixer = new THREE.AnimationMixer(root);
  }

  /** `moves` leads from a name of your choice to the address of a Mixamo FBX file. */
  static async load(folder: string, moves: Record<string, string>): Promise<Character> {
    const about = (await (await fetch(`${folder}/character.json`)).json()) as { face?: FacePlace };
    const model = await new GLTFLoader().loadAsync(`${folder}/body.glb`);
    const root = model.scene;
    root.traverse((o) => {
      if (o instanceof THREE.Mesh) {
        // The light is painted on already. Other materials add a shine that looks like plastic.
        o.material = new THREE.MeshLambertMaterial({ map: (o.material as THREE.MeshStandardMaterial).map });
        o.frustumCulled = false;
      }
    });
    const face = about.face && new Face(root, await new THREE.TextureLoader().loadAsync(`${folder}/face.webp`), about.face);
    const loader = new FBXLoader();
    const raw = await Promise.all(
      Object.entries(moves).map(async ([name, file]) => {
        const clip = (await loader.loadAsync(file)).animations[0];
        if (!clip) {
          throw new Error(`${file} has no animation`);
        }
        return [name, clip] as const;
      }),
    );
    const { clips } = fitMoves(Object.fromEntries(raw), mixamoSkeleton(), root, mixamoBones(root));
    return new Character(root, face ?? null, clips);
  }

  play(name: string, fade = 0.3): void {
    const clip = this.clips[name];
    if (!clip) {
      throw new Error(`No move "${name}". There are: ${Object.keys(this.clips).join(", ")}`);
    }
    const next = this.mixer.clipAction(clip);
    if (next === this.current) {
      return;
    }
    next.reset().play();
    if (this.current) {
      next.crossFadeFrom(this.current, fade, false);
    }
    this.current = next;
  }

  feel(feeling: Feeling | null): void {
    this.face?.feel(feeling);
  }

  /** `loudness` of the voice, from 0 to 1, moves the mouth. */
  update(seconds: number, loudness = 0): void {
    this.mixer.update(seconds);
    this.face?.update(seconds, loudness);
  }
}
