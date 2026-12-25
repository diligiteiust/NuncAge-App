// Shows finished characters with the skill's own runtime.
//   PROJECT=<folder with node_modules/three and vite> CHARACTERS=<folder> MOVES=<folder with .fbx> npx vite --config <this file>
// Then open  http://localhost:1433/?who=julian                              standing: front, side, back
//            ?who=julian&views=0,35&h=0.55&y=1.65                           the face (h = visible height, y = its middle, in meters)
//            ?who=julian&move=standard-walk&strip=0.3,0.8,1.3,1.8           one move at several times, from the front and the side
//            ?who=julian&feel=happy                                          a feeling (see runtime/face.ts)
// The page title turns to "ready", or to "failed: ...". Set OUT=<folder> and POST a picture to /save?name.png to keep it.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const skill = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const need = (name) => path.resolve(process.env[name] ?? (() => { throw new Error(`Set ${name}`); })());
const project = need("PROJECT");
const folders = { "/characters/": need("CHARACTERS"), "/moves/": need("MOVES") };
const page = `<!doctype html><meta charset="utf-8"><title>loading</title><style>body{margin:0;background:#8a93a5;overflow:hidden}</style>
<script type="module">
import * as THREE from "three";
import { Character } from "/@fs${skill}/runtime/character.ts";
try {
  const p = new URLSearchParams(location.search), numbers = (k, d) => (p.get(k) ?? d).split(",").map(Number);
  const move = p.get("move") ?? "neutral-idle";
  const it = await Character.load("/characters/" + p.get("who"), { [move]: "/moves/" + move + ".fbx" });
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight(0xffffff, 1.2);
  sun.position.set(2, 4, 3);
  scene.add(it.root, sun, new THREE.AmbientLight(0xffffff, 2.2));
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(innerWidth, innerHeight); r.setScissorTest(true); document.body.append(r.domElement);
  const times = p.get("strip") ? numbers("strip") : [0.5], views = numbers("views", p.get("strip") ? "0,70" : "0,90,180");
  const h = +(p.get("h") ?? 2.2), y = +(p.get("y") ?? 0.95);
  const across = p.get("strip") ? times.length : views.length, down = p.get("strip") ? views.length : 1;
  const w = innerWidth / across, t = innerHeight / down;
  const draw = (column, row, turn) => {
    const q = turn * Math.PI / 180, c = new THREE.OrthographicCamera(-h/2*w/t, h/2*w/t, h/2, -h/2, 0.1, 20);
    c.position.set(Math.sin(q) * 5, y, Math.cos(q) * 5); c.lookAt(0, y, 0);
    r.setViewport(column * w, (down - 1 - row) * t, w, t); r.setScissor(column * w, (down - 1 - row) * t, w, t); r.render(scene, c);
  };
  it.play(move, 0); it.feel(p.get("feel"));
  let now = 0;
  times.forEach((time, i) => {
    for (; now < time; now += 1 / 60) it.update(1 / 60);
    views.forEach((turn, k) => p.get("strip") ? draw(i, k, turn) : draw(k, 0, turn));
  });
  document.title = "ready";
} catch (e) { document.title = "failed: " + e.message; throw e; }
</script>`;

export default {
  root: project,
  clearScreen: false,
  // The skill lies outside of the project, so its files don't find the project's packages by themselves.
  resolve: { alias: [
    { find: /^three\/addons\//, replacement: path.join(project, "node_modules/three/examples/jsm") + "/" },
    { find: /^three$/, replacement: path.join(project, "node_modules/three/build/three.module.js") },
  ] },
  server: { port: +(process.env.PORT ?? 1433), strictPort: true, hmr: false, fs: { allow: [project, skill] } },
  plugins: [{
    name: "characters",
    configureServer(server) {
      server.middlewares.use(async (q, a, next) => {
        const address = decodeURIComponent(q.url.split("?")[0]);
        if (q.method === "POST" && address === "/save" && process.env.OUT) {
          const parts = [];
          for await (const part of q) parts.push(part);
          fs.writeFileSync(path.join(process.env.OUT, path.basename(q.url.split("?")[1])), Buffer.concat(parts));
          return a.end("ok");
        }
        for (const [start, folder] of Object.entries(folders)) {
          const file = path.join(folder, address.slice(start.length));
          if (address.startsWith(start) && file.startsWith(folder) && fs.existsSync(file)) {
            a.setHeader("cache-control", "no-store");
            return a.end(fs.readFileSync(file));
          }
        }
        if (address !== "/") return next();
        a.setHeader("content-type", "text/html");
        a.end(await server.transformIndexHtml(q.url, page));
      });
    },
  }],
};
