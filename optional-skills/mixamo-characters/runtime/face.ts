import * as THREE from "three";
import { Blink } from "./blink";

export type Feeling = "happy" | "laugh" | "sad" | "cry" | "angry" | "annoyed" | "sigh" | "surprised" | "shy";

/** Where the face picture sits on the resting body, in meters: its middle, its lower edge, its size. */
export interface FacePlace {
  x: number;
  y: number;
  size: number;
}

/** Places on the sheet made by scripts/faces.py. -1 shows the painted face. */
const PAINTED = -1;
const CLOSED = 0;
const EYES_HAPPY = 1;
const EYES_SAD = 2;
const EYES_ANGRY = 3;
const EYES_WIDE = 4;
const HALF = 5;
const MOUTH_SMALL = 8;
const MOUTH_OPEN = 9;
const MOUTH_ROUND = 10;
const MOUTH_WIDE = 11;
const MOUTH_SAD = 12;
const MOUTH_ANGRY = 13;
const MOUTH_SMILE = 14;

/** Eyes, and the mouth between words. */
const LOOKS: Record<Feeling, [eyes: number, mouth: number]> = {
  happy: [PAINTED, MOUTH_SMILE],
  laugh: [EYES_HAPPY, MOUTH_WIDE],
  sad: [EYES_SAD, MOUTH_SAD],
  cry: [CLOSED, MOUTH_SAD],
  angry: [EYES_ANGRY, MOUTH_ANGRY],
  annoyed: [EYES_ANGRY, PAINTED],
  sigh: [CLOSED, MOUTH_SMALL],
  surprised: [EYES_WIDE, MOUTH_ROUND],
  shy: [EYES_SAD, MOUTH_SMILE],
};
/** Closed eyes would look wrong for a long time. */
const LONGEST_CLOSED = 2.5;

/** Mouths change this often. Faster looks nervous. */
const MOUTH_SECONDS = 0.09;

/** Draws eyes and mouths over a face that is only painted on the body. */
export class Face {
  private readonly eyes = { value: PAINTED };
  private readonly mouth = { value: PAINTED };
  private readonly blink = new Blink();
  private nextMouth = 0;
  private feeling: Feeling | null = null;
  private felt = 0;
  private yawning = false;

  constructor(body: THREE.Object3D, sheet: THREE.Texture, place: FacePlace) {
    sheet.flipY = false;
    sheet.colorSpace = THREE.SRGBColorSpace;
    sheet.generateMipmaps = false;
    sheet.minFilter = THREE.LinearFilter;
    body.updateMatrixWorld(true);
    body.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh) {
        this.cover(o, sheet, place);
      }
    });
  }

  feel(feeling: Feeling | null): void {
    this.feeling = feeling;
    this.felt = 0;
  }

  yawn(on: boolean): void {
    this.yawning = on;
  }

  update(seconds: number, loudness: number): void {
    const closed = this.blink.update(seconds);
    this.felt += seconds;
    let [eyes, mouth] = this.feeling ? LOOKS[this.feeling] : [PAINTED, PAINTED];
    if (this.felt > LONGEST_CLOSED && (eyes === CLOSED || eyes === EYES_HAPPY)) {
      eyes = this.feeling === "laugh" ? PAINTED : EYES_SAD;
    }
    if (this.felt > LONGEST_CLOSED && this.feeling === "laugh") {
      mouth = MOUTH_SMILE;
    }
    if (this.yawning) {
      [eyes, mouth] = [CLOSED, MOUTH_OPEN];
    }
    const blinks = eyes !== CLOSED && eyes !== EYES_HAPPY;
    this.eyes.value = closed === 0 || !blinks ? eyes : closed < 1 ? HALF : CLOSED;

    this.nextMouth -= seconds;
    if (this.nextMouth <= 0) {
      this.nextMouth = MOUTH_SECONDS;
      this.mouth.value = mouthFor(loudness) ?? mouth;
    }
  }

  /** Finds the points of the face and adds the drawings to their material. */
  private cover(mesh: THREE.SkinnedMesh, sheet: THREE.Texture, place: FacePlace): void {
    const count = mesh.geometry.getAttribute("position").count;
    const normals = mesh.geometry.getAttribute("normal");
    const spots = new Float32Array(count * 3);
    const p = new THREE.Vector3();
    const deepest = this.middle(mesh, place);
    for (let i = 0; i < count; i += 1) {
      mesh.getVertexPosition(i, p).applyMatrix4(mesh.matrixWorld);
      const u = (p.x - place.x) / place.size + 0.5;
      const v = 1 - (p.y - place.y) / place.size;
      const front = p.z > deepest && normals.getZ(i) > 0;
      spots.set([u, v, front ? 1 : 0], i * 3);
    }
    mesh.geometry.setAttribute("faceSpot", new THREE.BufferAttribute(spots, 3));

    const material = mesh.material as THREE.Material;
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, {
        faceSheet: { value: sheet },
        faceEyes: this.eyes,
        faceMouth: this.mouth,
      });
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nattribute vec3 faceSpot;\nvarying vec3 vFaceSpot;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvFaceSpot = faceSpot;");
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <common>",
          `#include <common>
          varying vec3 vFaceSpot;
          uniform sampler2D faceSheet;
          uniform float faceEyes;
          uniform float faceMouth;
          vec3 drawFace(vec3 color, float tile) {
            vec2 spot = vFaceSpot.xy;
            if (tile < 0.0 || vFaceSpot.z < 0.5 || min(spot.x, spot.y) < 0.01 || max(spot.x, spot.y) > 0.99) {
              return color;
            }
            vec4 drawn = texture2D(faceSheet, (vec2(mod(tile, 4.0), floor(tile / 4.0)) + spot) / 4.0);
            return mix(color, drawn.rgb, drawn.a);
          }`,
        )
        .replace(
          "#include <map_fragment>",
          `#include <map_fragment>
          diffuseColor.rgb = drawFace(drawFace(diffuseColor.rgb, faceEyes), faceMouth);`,
        );
    };
  }

  /** The depth of the middle of the head. Everything behind it is not the face. */
  private middle(mesh: THREE.SkinnedMesh, place: FacePlace): number {
    const box = new THREE.Box3();
    const p = new THREE.Vector3();
    for (let i = 0; i < mesh.geometry.getAttribute("position").count; i += 1) {
      mesh.getVertexPosition(i, p).applyMatrix4(mesh.matrixWorld);
      if (p.y > place.y && Math.abs(p.x - place.x) < place.size / 2) {
        box.expandByPoint(p);
      }
    }
    return (box.min.z + box.max.z) / 2;
  }
}

/** Nothing when the voice is silent. */
function mouthFor(loudness: number): number | null {
  if (loudness < 0.08) {
    return null;
  }
  if (loudness < 0.3) {
    return MOUTH_SMALL;
  }
  if (loudness < 0.6) {
    return Math.random() < 0.35 ? MOUTH_ROUND : MOUTH_OPEN;
  }
  return Math.random() < 0.5 ? MOUTH_WIDE : MOUTH_OPEN;
}
