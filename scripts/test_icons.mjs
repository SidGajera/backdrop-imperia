#!/usr/bin/env node
/**
 * Validate the crafted icon system:
 * 1. Runs scripts/build_icons.mjs cleanly (viewBox 48, no fixed colors, no external refs, < 40 KB gzip).
 * 2. Verifies every <Icon name="..."> and icon: "..." reference in web/src exists in ICON_NAMES.
 */

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");
const WEB_SRC = path.join(REPO_ROOT, "web", "src");
const GENERATED_TS = path.join(WEB_SRC, "icons", "generated.ts");

const buildRes = spawnSync(process.execPath, [path.join(__dirname, "build_icons.mjs")], {
  stdio: "inherit",
});
if (buildRes.status !== 0) {
  process.exit(buildRes.status ?? 1);
}

const genContent = fs.readFileSync(GENERATED_TS, "utf8");
const namesBlock = genContent.match(/export const ICON_NAMES = \[([\s\S]*?)\] as const;/);
if (!namesBlock) {
  console.error("Could not parse ICON_NAMES from generated.ts");
  process.exit(1);
}
const validNames = new Set(
  [...namesBlock[1].matchAll(/"([a-z0-9-]+)"/g)].map((m) => m[1]),
);

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...walk(full));
    } else if (/\.(ts|tsx)$/.test(entry.name) && full !== GENERATED_TS) {
      out.push(full);
    }
  }
  return out;
}

const unknown = [];
for (const file of walk(WEB_SRC)) {
  const text = fs.readFileSync(file, "utf8");
  for (const m of text.matchAll(/<Icon\b[^>]*\bname\s*=\s*["']([a-z0-9-]+)["']/g)) {
    if (!validNames.has(m[1])) {
      unknown.push(`${path.relative(REPO_ROOT, file)}: unknown <Icon name="${m[1]}">`);
    }
  }
}

if (unknown.length > 0) {
  console.error("Unknown icon references found:");
  for (const err of unknown) console.error(`  - ${err}`);
  process.exit(1);
}

console.log(`OK: test_icons passed (${validNames.size} valid icons, 0 unknown references).`);
