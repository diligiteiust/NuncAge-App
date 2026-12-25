// Lists a folder of Mixamo FBX files, so that a move can be picked without opening them.
//
// node moves.mjs <project with node_modules/three> <folder with .fbx> [part/parts] > moves.csv
//
// file, seconds, forward / side / up: how far the hips go from the first to the last picture, in meters (forward is where the body looks),
// low: the lowest place of the hips compared with standing (0.3 = lies or sits on the floor), loops: ends in the pose it began with,
// bones, skin: whether a body is inside.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [project, folder, share = "0/1"] = process.argv.slice(2);
const three = path.resolve(project, "node_modules/three");
const { FBXLoader } = await import(pathToFileURL(three + "/examples/jsm/loaders/FBXLoader.js"));
globalThis.window ??= globalThis;
globalThis.document ??= { createElementNS: () => ({ addEventListener() {}, removeEventListener() {}, style: {} }) };
console.warn = () => {};
const [part, parts] = share.split("/").map(Number);
const files = fs.readdirSync(folder).filter((f) => f.toLowerCase().endsWith(".fbx")).sort();
if (part === 0) console.log("file,seconds,forward,side,up,low,loops,bones,skin");
for (let i = part; i < files.length; i += parts) {
  const name = files[i];
  const cell = /[",]/.test(name) ? `"${name.replaceAll('"', '""')}"` : name;
  try {
    const data = fs.readFileSync(path.join(folder, name));
    const it = new FBXLoader().parse(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), "");
    let bones = 0, skin = false;
    it.traverse((o) => { bones += o.isBone ? 1 : 0; skin ||= !!o.isSkinnedMesh; });
    const clip = it.animations.reduce((a, b) => (a && a.tracks.length >= b.tracks.length ? a : b), null);
    const hips = clip.tracks.find((t) => /Hips\.position$/.test(t.name)).values;
    const n = hips.length - 3, m = (v) => (v / 100).toFixed(2);
    let low = Infinity;
    for (let k = 1; k < hips.length; k += 3) low = Math.min(low, hips[k]);
    let apart = 0;
    for (const t of clip.tracks) {
      if (!t.name.endsWith(".quaternion")) continue;
      const v = t.values, e = v.length - 4;
      apart = Math.max(apart, 2 * Math.acos(Math.min(1, Math.abs(v[0] * v[e] + v[1] * v[e + 1] + v[2] * v[e + 2] + v[3] * v[e + 3]))));
    }
    console.log([cell, clip.duration.toFixed(2), m(hips[n + 2] - hips[2]), m(hips[n] - hips[0]), m(hips[n + 1] - hips[1]), (low / 100).toFixed(2), apart < 0.2 ? "yes" : "no", bones, skin ? "yes" : "no"].join(","));
  } catch (e) {
    console.log([cell, "", "", "", "", "", "", "", "failed: " + String(e.message).replaceAll(",", " ").slice(0, 60)].join(","));
  }
}
