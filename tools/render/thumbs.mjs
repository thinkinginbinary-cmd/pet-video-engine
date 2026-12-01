// Renders YouTube thumbnail stills (the "Thumbnail" composition) with one bundle and one browser tab.
//   node tools/render/thumbs.mjs <jobs.json>
// jobs.json: [{"props": {...thumbnail props...}, "out": "out/<p>/thumbnails/t1.png"}, ...]
// Optional env REMOTION_BROWSER: path to a Chrome / headless-shell binary (otherwise Remotion's own).
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition, openBrowser } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";

const jobs = JSON.parse(fs.readFileSync(process.argv[2], "utf-8"));
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
const browserExecutable = process.env.REMOTION_BROWSER || null;
const browser = await openBrowser("chrome", { browserExecutable });
for (const job of jobs) {
  fs.mkdirSync(path.dirname(job.out), { recursive: true });
  const composition = await selectComposition({ serveUrl, id: "Thumbnail", inputProps: job.props, puppeteerInstance: browser, browserExecutable });
  await renderStill({ composition, serveUrl, output: job.out, frame: 0, inputProps: job.props, imageFormat: "png", scale: 1, puppeteerInstance: browser, browserExecutable });
  console.log(`thumbnail ${job.out}`);
}
await browser.close({ silent: true });
