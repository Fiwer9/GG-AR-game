import { mkdirSync } from "node:fs"
import { execFileSync } from "node:child_process"
const dest = "node_modules/.mindar"
mkdirSync(dest, { recursive: true })
execFileSync(
  process.execPath,
  [process.env.npm_execpath, "pack", "mind-ar@1.2.5", "--ignore-scripts", "--pack-destination", dest],
  { stdio: "inherit" },
)
execFileSync("tar", [
  "-xf",
  dest + "/mind-ar-1.2.5.tgz",
  "-C",
  dest,
  "--strip-components=2",
  "package/dist/controller-mGt1s8dJ.js",
  "package/dist/ui-fBadYuor.js",
  "package/dist/mindar-image.prod.js",
])
