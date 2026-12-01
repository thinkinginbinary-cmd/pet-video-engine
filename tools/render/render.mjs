// One render job per process, for an 8 GB laptop (driven by tools/render/chunked.py, which retries a failed job
// in a fresh process, so every attempt gets a fresh browser):
//   node tools/render/render.mjs bundle <bundleDir>
//   node tools/render/render.mjs chunk  <bundleDir> <props.json> <out.mp4> <startFrame> <endFrame>
//   node tools/render/render.mjs clip   <bundleDir> <clipProps.json> <out.mp4>      (ArchivePhotoClip)
//   node tools/render/render.mjs audio  <bundleDir> <props.json> <out.wav>
// One browser tab (concurrency 1), JPEG frames, the browser closed when the job ends. Remotion's browser start
// timeout is fixed at 25 s in its code; on a busy laptop Chrome can take longer, so it is raised to 120 s here,
// and frames get 120 s each (delayRender timeout). Temp files go to cache/tmp on D: (CLAUDE.md).
import { bundle } from "@remotion/bundler";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const TIMEOUT_MS = 120000;
// Tabs per job: 1 on the laptop (8 GB); the cloud render (Colab) sets more. A Chrome binary can be given too.
const CONCURRENCY = Math.max(1, Number(process.env.RENDER_CONCURRENCY || 1));
const BROWSER = process.env.REMOTION_BROWSER || null;
const tmp = path.resolve("cache", "tmp");
fs.mkdirSync(tmp, { recursive: true });
process.env.TEMP = tmp;
process.env.TMP = tmp;
process.env.TMPDIR = tmp;

// Raise the browser start timeout (25 s, hard-coded in @remotion/renderer's open-browser.js).
const require = createRequire(import.meta.url);
const launcher = require(path.join(path.dirname(require.resolve("@remotion/renderer")), "browser", "Launcher.js"));
const launchChrome = launcher.launchChrome;
launcher.launchChrome = (opts) => launchChrome({ ...opts, timeout: TIMEOUT_MS });
// The CommonJS build (the one patched above); `import` would load a separate ESM copy without the patch.
const { openBrowser, renderMedia, selectComposition } = require("@remotion/renderer");

const [mode, ...args] = process.argv.slice(2);

const withBrowser = async (fn) => {
  const browser = await openBrowser("chrome", { browserExecutable: BROWSER });
  try {
    return await fn(browser);
  } finally {
    await browser.close({ silent: true }).catch(() => {});
  }
};

const progress = (label) => {
  let last = -1;
  return ({ renderedFrames, encodedFrames }) => {
    const n = Math.max(renderedFrames ?? 0, encodedFrames ?? 0);
    if (n - last >= 150) {
      last = n;
      console.log(`    ${label}: ${n} frames`);
    }
  };
};

if (mode === "bundle") {
  const [outDir] = args;
  const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public"), outDir: path.resolve(outDir) });
  console.log(`bundled: ${serveUrl}`);
} else if (mode === "chunk" || mode === "audio") {
  const [serveUrl, propsPath, out, start, end] = args;
  const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf-8"));
  await withBrowser(async (browser) => {
    const composition = await selectComposition({ serveUrl, id: "BreedDocVideo", inputProps, puppeteerInstance: browser, timeoutInMilliseconds: TIMEOUT_MS });
    const common = { composition, serveUrl, inputProps, outputLocation: out, puppeteerInstance: browser, concurrency: CONCURRENCY,
      timeoutInMilliseconds: TIMEOUT_MS, overwrite: true, logLevel: "error" };
    if (mode === "chunk") {
      await renderMedia({ ...common, codec: "h264", crf: 18, pixelFormat: "yuv420p", imageFormat: "jpeg", jpegQuality: 90, muted: true,
        frameRange: [Number(start), Number(end)], onProgress: progress(`frames ${start}-${end}`) });
    } else {
      await renderMedia({ ...common, codec: "wav", ...(start !== undefined ? { frameRange: [Number(start), Number(end)] } : {}) });
    }
  });
  console.log(`rendered: ${out}`);
} else if (mode === "clip") {
  const [serveUrl, propsPath, out] = args;
  const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf-8"));
  await withBrowser(async (browser) => {
    const composition = await selectComposition({ serveUrl, id: "ArchivePhotoClip", inputProps, puppeteerInstance: browser, timeoutInMilliseconds: TIMEOUT_MS });
    await renderMedia({ composition, serveUrl, inputProps, outputLocation: out, puppeteerInstance: browser, concurrency: CONCURRENCY,
      timeoutInMilliseconds: TIMEOUT_MS, overwrite: true, logLevel: "error", codec: "h264", crf: 16, pixelFormat: "yuv420p",
      imageFormat: "jpeg", jpegQuality: 92, muted: true });
  });
  console.log(`rendered: ${out}`);
} else {
  console.error("usage: render.mjs bundle|chunk|clip|audio ...");
  process.exit(2);
}
process.exit(0);
