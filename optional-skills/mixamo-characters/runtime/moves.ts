import * as THREE from "three";
import skeleton from "./skeleton.json";

const FRAMES_PER_SECOND = 30;

/**
 * These bones are turned until they point the same way as in the T-pose of the Mixamo clips.
 * Models usually stand with lowered arms. Each bone is listed with the one it points to.
 */
const POINTS_TO: Record<string, string> = {
  LeftShoulder: "LeftArm",
  LeftArm: "LeftForeArm",
  LeftForeArm: "LeftHand",
  RightShoulder: "RightArm",
  RightArm: "RightForeArm",
  RightForeArm: "RightHand",
  LeftUpLeg: "LeftLeg",
  LeftLeg: "LeftFoot",
  RightUpLeg: "RightLeg",
  RightLeg: "RightFoot",
};
const FINGERS = ["Thumb", "Index", "Middle", "Ring", "Pinky"];

/** Hands stay this far from the middle of the thighs, in meters for a body as tall as the Mixamo skeleton. */
const BESIDE_THIGH = 0.125;

interface Pair {
  name: string;
  from: THREE.Object3D;
  to: THREE.Object3D;
  /** Leads from the clip's rotation to the model's, both in world space. */
  before: THREE.Quaternion;
  after: THREE.Quaternion;
}

/** A bone, or what holds one: its name, its parent in the list, its place, and its turn. */
type Joint = [name: string, parent: number, place: number[], turn: number[], scale: number];

/** The bones that all Mixamo clips move, in their T-pose. It has no body. */
export function mixamoSkeleton(): THREE.Object3D {
  const nodes = (skeleton as unknown as Joint[]).map(([name, , place, turn, scale]) => {
    const node = new THREE.Object3D();
    node.name = name;
    node.position.fromArray(place);
    node.quaternion.fromArray(turn);
    node.scale.setScalar(scale);
    return node;
  });
  (skeleton as unknown as Joint[]).forEach(([, parent], i) => nodes[parent]?.add(nodes[i]!));
  return nodes[0]!;
}

/** Bones by their Mixamo name without the prefix, such as `LeftArm`. */
export function mixamoBones(body: THREE.Object3D): Map<string, THREE.Object3D> {
  const bones = new Map<string, THREE.Object3D>();
  body.traverse((o) => {
    const name = /^mixamorig\d*:?(.+)$/.exec(o.name)?.[1];
    if (name && !bones.has(name)) {
      bones.set(name, o);
    }
  });
  return bones;
}

const place = (o: THREE.Object3D): THREE.Vector3 => o.getWorldPosition(new THREE.Vector3());
const turn = (o: THREE.Object3D): THREE.Quaternion => o.getWorldQuaternion(new THREE.Quaternion());

/** Turns the whole arm away when the hand would be inside the thigh of a wider body. */
function keepHandOut(bones: Map<string, THREE.Object3D>, side: "Left" | "Right", distance: number): void {
  const arm = bones.get(`${side}Arm`);
  const hand = bones.get(`${side}HandMiddle1`) ?? bones.get(`${side}Hand`);
  const [hip, knee] = [bones.get(`${side}UpLeg`), bones.get(`${side}Leg`)];
  if (!arm || !hand || !hip || !knee) {
    return;
  }
  const at = place(hand);
  const thigh = new THREE.Line3(place(hip), place(knee));
  const nearest = thigh.closestPointToPoint(at, true, new THREE.Vector3());
  const away = at.clone().sub(nearest);
  const missing = distance - away.length();
  if (missing <= 0) {
    return;
  }
  const shoulder = place(arm);
  const from = at.clone().sub(shoulder).normalize();
  const to = at.add(away.setLength(missing)).sub(shoulder).normalize();
  const world = new THREE.Quaternion().setFromUnitVectors(from, to).multiply(turn(arm));
  arm.quaternion.copy(turn(arm.parent!).invert().multiply(world));
  arm.updateMatrixWorld(true);
}

/** The turn of a palm: along the hand, and across the knuckles. */
function palm(bones: Map<string, THREE.Object3D>, side: string, across: string): THREE.Quaternion {
  const at = (name: string): THREE.Vector3 => place(bones.get(`${side}Hand${name}`)!);
  const along = at("Middle1").sub(at("")).normalize();
  const up = at(across).sub(at("Index1")).cross(along).normalize();
  return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(along, up, along.clone().cross(up)));
}

/** Turns hands like the source's palms, and straightens fingers that are curled in the resting pose. */
function alignHand(
  bones: Map<string, THREE.Object3D>,
  source: Map<string, THREE.Object3D>,
  side: "Left" | "Right",
  aligned: Map<string, THREE.Quaternion>,
): void {
  const has = (name: string): boolean => bones.has(name) && source.has(name);
  const across = ["Pinky1", "Ring1"].find((name) => has(`${side}Hand${name}`));
  const flat =
    across && has(`${side}HandIndex1`) && has(`${side}HandMiddle1`)
      ? palm(source, side, across).multiply(palm(bones, side, across).invert())
      : (aligned.get(`${side}ForeArm`) ?? new THREE.Quaternion());
  aligned.set(`${side}Hand`, flat);
  for (const finger of FINGERS) {
    let last = flat;
    for (const joint of [1, 2, 3, 4]) {
      const name = `${side}Hand${finger}${joint}`;
      const next = `${side}Hand${finger}${joint + 1}`;
      if (has(name) && has(next)) {
        const points = place(bones.get(next)!).sub(place(bones.get(name)!)).normalize().applyQuaternion(last);
        const wants = place(source.get(next)!).sub(place(source.get(name)!)).normalize();
        last = new THREE.Quaternion().setFromUnitVectors(points, wants).multiply(last);
      }
      aligned.set(name, last);
    }
  }
}

/**
 * For moves that lead upwards. The way up is taken out of the clip, so the body stays in the picture and the
 * picture itself can move: all of it, or only what is higher than at the start. "stay" only keeps the body on its spot.
 */
export type Lift = "all" | "above" | "stay";

export interface Fitted<Name extends string> {
  clips: Record<Name, THREE.AnimationClip>;
  /** Meters above the start, for each frame of the moves with a lift. */
  lifts: Partial<Record<Name, number[]>>;
}

/** The value of a lift at a time in its move. */
export function liftAt(lift: number[], time: number): number {
  const at = Math.min(lift.length - 1, Math.max(0, time * FRAMES_PER_SECOND));
  const [low, high] = [Math.floor(at), Math.ceil(at)];
  return THREE.MathUtils.lerp(lift[low]!, lift[high]!, at - low);
}

/**
 * Rewrites clips made for `source`, a Mixamo body in its T-pose, for another body.
 * `bones` holds the other body's bones by their Mixamo names. Both must stand upright, face
 * the same way, and be in their resting pose.
 */
export function fitMoves<Name extends string>(
  clips: Record<Name, THREE.AnimationClip>,
  source: THREE.Object3D,
  body: THREE.Object3D,
  bones: Map<string, THREE.Object3D>,
  lifted: Partial<Record<Name, Lift>> = {},
): Fitted<Name> {
  source.updateMatrixWorld(true);
  body.updateMatrixWorld(true);
  const sourceBones = mixamoBones(source);

  const aligned = new Map<string, THREE.Quaternion>();
  for (const [name, next] of Object.entries(POINTS_TO)) {
    const [a, b] = [bones.get(name), bones.get(next)];
    const [c, d] = [sourceBones.get(name), sourceBones.get(next)];
    if (a && b && c && d) {
      const has = place(b).sub(place(a)).normalize();
      const wants = place(d).sub(place(c)).normalize();
      aligned.set(name, new THREE.Quaternion().setFromUnitVectors(has, wants));
    }
  }
  alignHand(bones, sourceBones, "Left", aligned);
  alignHand(bones, sourceBones, "Right", aligned);
  const pairs: Pair[] = [];
  // `traverse` visits parents first, which the conversion below needs.
  const names = new Map([...bones].map(([name, bone]) => [bone, name]));
  body.traverse((to) => {
    const name = names.get(to);
    const from = name && sourceBones.get(name);
    if (!name || !from) {
      return;
    }
    const align = aligned.get(name) ?? new THREE.Quaternion();
    pairs.push({ name, from, to, before: turn(from).invert(), after: align.clone().multiply(turn(to)) });
  });
  const hips = pairs.find((p) => p.name === "Hips");
  if (!hips) {
    throw new Error("The body has no hips bone");
  }

  const sourceHips = place(hips.from);
  const bodyHips = place(hips.to);
  const size = bodyHips.y / sourceHips.y;
  const rest = pairs.map(({ to }) => ({ to, position: to.position.clone(), turn: to.quaternion.clone() }));
  const mixer = new THREE.AnimationMixer(source);

  const fit = (clip: THREE.AnimationClip, lift?: Lift): { clip: THREE.AnimationClip; way: number[] } => {
    const way: number[] = [];
    let first: THREE.Vector3 | null = null;
    const action = mixer.clipAction(clip);
    action.reset().play();
    const count = Math.max(2, Math.round(clip.duration * FRAMES_PER_SECOND) + 1);
    const times: number[] = [];
    const turns = pairs.map((): number[] => []);
    const places: number[] = [];
    const parentTurn = new THREE.Quaternion();
    for (let i = 0; i < count; i += 1) {
      // The very end would already show the first frame again.
      const time = (clip.duration * i) / (count - 1);
      mixer.setTime(Math.min(time, clip.duration - 1e-4));
      source.updateMatrixWorld(true);
      times.push(time);
      const moved = place(hips.from).sub(sourceHips).multiplyScalar(size).add(bodyHips);
      first ??= moved.clone();
      if (lift === "stay") {
        moved.set(first.x, moved.y, first.z);
      } else if (lift) {
        const up = moved.y - first.y;
        way.push(lift === "all" ? up : Math.max(0, up));
        moved.set(first.x, lift === "all" ? first.y : Math.min(first.y, moved.y), first.z);
      }
      hips.to.position.copy(hips.to.parent!.worldToLocal(moved));
      hips.to.position.toArray(places, i * 3);
      pairs.forEach(({ from, to, before, after }) => {
        const wanted = turn(from).multiply(before).multiply(after);
        to.parent!.getWorldQuaternion(parentTurn);
        to.quaternion.copy(parentTurn.invert().multiply(wanted));
        to.updateMatrixWorld(true);
      });
      keepHandOut(bones, "Left", BESIDE_THIGH * size);
      keepHandOut(bones, "Right", BESIDE_THIGH * size);
      pairs.forEach(({ to }, p) => to.quaternion.toArray(turns[p]!, i * 4));
    }
    action.stop();
    for (const r of rest) {
      r.to.position.copy(r.position);
      r.to.quaternion.copy(r.turn);
    }
    body.updateMatrixWorld(true);
    const fitted = new THREE.AnimationClip(clip.name, clip.duration, [
      new THREE.VectorKeyframeTrack(`${hips.to.uuid}.position`, times, places),
      ...pairs.map(
        ({ to }, p) => new THREE.QuaternionKeyframeTrack(`${to.uuid}.quaternion`, times, turns[p]!),
      ),
    ]);
    return { clip: fitted, way };
  };
  const all: Fitted<Name> = { clips: {} as Record<Name, THREE.AnimationClip>, lifts: {} };
  for (const name of Object.keys(clips) as Name[]) {
    const { clip, way } = fit(clips[name], lifted[name]);
    all.clips[name] = clip;
    if (way.length > 0) {
      all.lifts[name] = way;
    }
  }
  mixer.uncacheRoot(source);
  return all;
}
