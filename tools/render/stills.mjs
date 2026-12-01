// Renders still frames of a composition with one bundle (fast checks before any video render).
//   node tools/render/stills.mjs <props.json> <outDir> <frame> [<frame> ...]   (or --frames-file <json list>)
// Writes <outDir>/f<frame>.jpg. Memory-safe for an 8 GB laptop: one browser tab, frames one at a time.
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition, openBrowser } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";

const [propsPath, outDir, ...rest] = process.argv.slice(2);
let frames = rest.map(Number);
if (rest[0] === "--frames-file") frames = JSON.parse(fs.readFileSync(rest[1], "utf-8"));
const comp = process.env.COMP || "BreedDocVideo";
const scale = Number(process.env.SCALE || "0.5");
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf-8"));
fs.mkdirSync(outDir, { recursive: true });
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
const browserExecutable = process.env.REMOTION_BROWSER || null; // optional: a Chrome binary to use instead of Remotion's own
const browser = await openBrowser("chrome", { browserExecutable });
const composition = await selectComposition({ serveUrl, id: comp, inputProps, puppeteerInstance: browser });
for (const f of frames) {
  const frame = Math.min(f, composition.durationInFrames - 1);
  await renderStill({ composition, serveUrl, output: path.join(outDir, `f${frame}.jpg`), frame, inputProps, imageFormat: "jpeg", jpegQuality: 85, scale, puppeteerInstance: browser });
  console.log(`still ${frame}`);
}
await browser.close({ silent: true });
