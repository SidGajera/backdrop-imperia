import fs from "node:fs";
import path from "node:path";

const webRoot = process.cwd();
const standaloneDir = path.join(webRoot, ".next", "standalone");

if (!fs.existsSync(standaloneDir)) {
  console.error("Missing .next/standalone. Run `npm run build` first.");
  process.exit(1);
}

const publicSrc = path.join(webRoot, "public");
const publicDst = path.join(standaloneDir, "public");
if (fs.existsSync(publicSrc)) {
  fs.cpSync(publicSrc, publicDst, { recursive: true, force: true });
}

const staticSrc = path.join(webRoot, ".next", "static");
const staticDst = path.join(standaloneDir, ".next", "static");
if (fs.existsSync(staticSrc)) {
  fs.cpSync(staticSrc, staticDst, { recursive: true, force: true });
}

console.log("Prepared .next/standalone with public/ and .next/static/");
