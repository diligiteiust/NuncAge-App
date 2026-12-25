// Writes runtime/skeleton.json: places and turns of Mixamo's bones in the T-pose. moves.ts needs it to fit moves to other bodies.
//
// node skeleton.mjs <project with node_modules/three> <T-pose.fbx> <skeleton.json>
//
// The file: on mixamo.com choose the character "Y Bot" and download it with no animation, as FBX Binary, in the T-pose, with skin.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [project, source, out] = process.argv.slice(2);
const { FBXLoader } = await import(pathToFileURL(path.resolve(project, "node_modules/three/examples/jsm/loaders/FBXLoader.js")));
globalThis.window ??= globalThis;
console.warn = () => {};
const data = fs.readFileSync(source);
const root = new FBXLoader().parse(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), "");
const all = []; // The root turns Mixamo's centimeters into meters.
(function add(b, parent) {
  if (b !== root && !b.isBone) return;
  const i = all.length;
  all.push([b === root ? "" : b.name, parent, b.position.toArray(), b.quaternion.toArray(), b === root ? 0.01 : b.scale.x]);
  b.children.forEach((child) => add(child, i));
})(root, -1);
if (all.length < 100) throw new Error("This file has no body. Download the character itself, with skin.");
if (!all.some(([name]) => name === "mixamorigHips")) throw new Error("No bone mixamorigHips. Is this a file from Mixamo?");
fs.writeFileSync(out, JSON.stringify(all));
console.log("SKELETON", all.length, "bones");
