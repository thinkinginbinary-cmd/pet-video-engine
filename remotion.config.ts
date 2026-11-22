/**
 * Note: When using the Node.JS APIs, the config file
 * doesn't apply. Instead, pass options directly to the APIs.
 *
 * All configuration options: https://remotion.dev/docs/config
 */

import { Config } from "@remotion/cli/config";
import fs from "node:fs";
import path from "node:path";

// Keep Remotion's temporary frames/bundles on D: (inside the project) instead of C:\...\Temp.
const projectTmp = path.join(process.cwd(), "cache", "tmp");
fs.mkdirSync(projectTmp, { recursive: true });
process.env.TEMP = projectTmp;
process.env.TMP = projectTmp;
process.env.TMPDIR = projectTmp;

Config.setRspack(true);
Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setDefaultPremountInSeconds(2);
