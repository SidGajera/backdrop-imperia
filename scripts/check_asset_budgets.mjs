#!/usr/bin/env node
/**
 * Check non-media asset budgets from PROMPT.md 1.19 and 1.20.
 * Emits CI warnings (exit 0) for owner review; pass --strict to fail on warnings.
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import zlib from "node:zlib";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");
const WEB_ROOT = path.join(REPO_ROOT, "web");
const STRICT = process.argv.includes("--strict");

const BUDGETS = {
  iconSpriteGzipBytes: 40 * 1024,
  cssTotalRawBytes: 120 * 1024,
  jsLargestChunkRawBytes: 250 * 1024,
  fontsTotalRawBytes: 400 * 1024,
  faviconMaxBytes: 100 * 1024,
};

function walk(dir) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else out.push(full);
  }
  return out;
}

const warnings = [];
const lines = [];

const spritePath = path.join(WEB_ROOT, "public", "icons", "sprite.svg");
if (fs.existsSync(spritePath)) {
  const buf = fs.readFileSync(spritePath);
  const gz = zlib.gzipSync(buf).length;
  lines.push(`icon-sprite: ${buf.length} B raw / ${gz} B gzip (budget ${BUDGETS.iconSpriteGzipBytes} B gzip)`);
  if (gz > BUDGETS.iconSpriteGzipBytes) {
    warnings.push(`Icon sprite gzip (${gz} B) exceeds ${BUDGETS.iconSpriteGzipBytes} B budget.`);
  }
}

for (const name of ["favicon.ico", "brand/icon-32.png", "brand/icon-180.png", "brand/icon-192.png", "brand/icon-512.png"]) {
  const p = path.join(WEB_ROOT, "public", name);
  if (fs.existsSync(p)) {
    const sz = fs.statSync(p).size;
    lines.push(`${name}: ${sz} B (budget ${BUDGETS.faviconMaxBytes} B)`);
    if (sz > BUDGETS.faviconMaxBytes) {
      warnings.push(`${name} (${sz} B) exceeds ${BUDGETS.faviconMaxBytes} B budget.`);
    }
  }
}

const staticDir = path.join(WEB_ROOT, ".next", "static");
if (fs.existsSync(staticDir)) {
  const files = walk(staticDir);
  const css = files.filter((f) => f.endsWith(".css"));
  const js = files.filter((f) => f.endsWith(".js"));
  const woff2 = files.filter((f) => f.endsWith(".woff2"));

  const cssBytes = css.reduce((acc, f) => acc + fs.statSync(f).size, 0);
  const jsBytes = js.reduce((acc, f) => acc + fs.statSync(f).size, 0);
  const largestJs = js.reduce(
    (max, f) => Math.max(max, fs.statSync(f).size),
    0,
  );
  const fontBytes = woff2.reduce((acc, f) => acc + fs.statSync(f).size, 0);

  lines.push(`css (${css.length} files): ${cssBytes} B raw (budget ${BUDGETS.cssTotalRawBytes} B)`);
  lines.push(`js (${js.length} chunks): ${jsBytes} B total, largest ${largestJs} B (budget ${BUDGETS.jsLargestChunkRawBytes} B)`);
  lines.push(`fonts (${woff2.length} woff2): ${fontBytes} B raw (budget ${BUDGETS.fontsTotalRawBytes} B)`);

  if (cssBytes > BUDGETS.cssTotalRawBytes) {
    warnings.push(`CSS total (${cssBytes} B) exceeds ${BUDGETS.cssTotalRawBytes} B budget.`);
  }
  if (largestJs > BUDGETS.jsLargestChunkRawBytes) {
    warnings.push(`Largest JS chunk (${largestJs} B) exceeds ${BUDGETS.jsLargestChunkRawBytes} B budget.`);
  }
  if (fontBytes > BUDGETS.fontsTotalRawBytes) {
    warnings.push(`Self-hosted fonts (${fontBytes} B) exceed ${BUDGETS.fontsTotalRawBytes} B budget.`);
  }
} else {
  warnings.push("web/.next/static not found. Run `npm run build` first.");
}

for (const l of lines) console.log(l);
if (warnings.length > 0) {
  for (const w of warnings) {
    if (process.env.GITHUB_ACTIONS) {
      console.log(`::warning::${w}`);
    } else {
      console.warn(`WARNING: ${w}`);
    }
  }
  if (STRICT) process.exit(1);
}
console.log(
  warnings.length === 0
    ? "OK: All non-media asset budgets passed."
    : `WARN: ${warnings.length} asset budget warning(s) reported for review.`,
);
