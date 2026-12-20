import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "@playwright/test";

const WEB_ROOT = process.cwd();
const LABEL = process.env.LHCI_LABEL ?? "";
const OUT_BASE = path.join(WEB_ROOT, ".lighthouseci", LABEL || ".");

function resolveChromePath() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  try {
    const pwPath = chromium.executablePath();
    if (pwPath && fs.existsSync(pwPath)) {
      return pwPath;
    }
  } catch {
    // Fall through to scanning the Playwright browser cache.
  }

  const cacheRoots = [
    process.env.PLAYWRIGHT_BROWSERS_PATH,
    process.env.LOCALAPPDATA ? path.join(process.env.LOCALAPPDATA, "ms-playwright") : null,
    path.join(os.homedir(), ".cache", "ms-playwright"),
    path.join(os.homedir(), "Library", "Caches", "ms-playwright"),
  ].filter(Boolean);

  for (const root of cacheRoots) {
    if (!fs.existsSync(root)) continue;
    const dirs = fs
      .readdirSync(root, { withFileTypes: true })
      .filter((d) => d.isDirectory() && d.name.startsWith("chromium-"))
      .sort((a, b) => b.name.localeCompare(a.name));
    for (const dir of dirs) {
      const candidates = [
        path.join(root, dir.name, "chrome-win64", "chrome.exe"),
        path.join(root, dir.name, "chrome-win", "chrome.exe"),
        path.join(root, dir.name, "chrome-linux", "chrome"),
        path.join(root, dir.name, "chrome-linux64", "chrome"),
        path.join(root, dir.name, "chrome-mac", "Chromium.app", "Contents", "MacOS", "Chromium"),
      ];
      for (const candidate of candidates) {
        if (fs.existsSync(candidate)) {
          return candidate;
        }
      }
    }
  }
  return null;
}

function median(values) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid];
}

function summarizeReportDir(dir) {
  const manifestPath = path.join(dir, "manifest.json");
  let reportPaths = [];
  if (fs.existsSync(manifestPath)) {
    const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
    reportPaths = manifest.map((entry) => entry.jsonPath).filter((p) => p && fs.existsSync(p));
  } else if (fs.existsSync(dir)) {
    reportPaths = fs
      .readdirSync(dir)
      .filter((f) => f.endsWith(".json") && (f.startsWith("lhr-") || f.endsWith(".report.json")))
      .sort()
      .map((f) => path.join(dir, f));
  }
  const byUrl = new Map();
  for (const reportPath of reportPaths) {
    const raw = JSON.parse(fs.readFileSync(reportPath, "utf8"));
    const url = raw.finalDisplayedUrl || raw.requestedUrl;
    const list = byUrl.get(url) ?? [];
    list.push({
      perf: Math.round((raw.categories?.performance?.score ?? 0) * 100),
      a11y: Math.round((raw.categories?.accessibility?.score ?? 0) * 100),
      bp: Math.round((raw.categories?.["best-practices"]?.score ?? 0) * 100),
      seo: Math.round((raw.categories?.seo?.score ?? 0) * 100),
      lcp: raw.audits?.["largest-contentful-paint"]?.numericValue ?? null,
      cls: raw.audits?.["cumulative-layout-shift"]?.numericValue ?? null,
      tbt: raw.audits?.["total-blocking-time"]?.numericValue ?? null,
      inp: raw.audits?.["interaction-to-next-paint"]?.numericValue ?? null,
      failedAudits: Object.values(raw.audits ?? {})
        .filter((a) => a.score !== null && a.score < 0.9 && a.details?.type !== "debugdata")
        .map((a) => ({
          id: a.id,
          title: a.title,
          score: a.score,
          displayValue: a.displayValue ?? null,
        }))
        .slice(0, 12),
    });
    byUrl.set(url, list);
  }

  return [...byUrl.entries()].map(([url, runs]) => {
    const nums = (fn) => runs.map(fn).filter((v) => typeof v === "number");
    const lastRun = runs[runs.length - 1];
    return {
      url,
      runs: runs.length,
      perf: Math.round(median(nums((r) => r.perf)) ?? 0),
      a11y: Math.round(median(nums((r) => r.a11y)) ?? 0),
      bp: Math.round(median(nums((r) => r.bp)) ?? 0),
      seo: Math.round(median(nums((r) => r.seo)) ?? 0),
      lcpMs: Math.round(median(nums((r) => r.lcp)) ?? 0),
      cls: Number((median(nums((r) => r.cls)) ?? 0).toFixed(4)),
      tbtMs: Math.round(median(nums((r) => r.tbt)) ?? 0),
      inpMs: nums((r) => r.inp).length > 0 ? Math.round(median(nums((r) => r.inp))) : null,
      sampleFailures: lastRun?.failedAudits ?? [],
    };
  });
}

function runProfile(name, configFile, chromePath) {
  const outputDir = path.join(OUT_BASE, name);
  fs.mkdirSync(outputDir, { recursive: true });
  // Clear stale run JSONs so median calculations only include this execution.
  for (const f of fs.readdirSync(outputDir)) {
    if (f.startsWith("lhr-") || f.endsWith(".html") || f === "manifest.json" || f === "assertion-results.json") {
      fs.rmSync(path.join(outputDir, f), { force: true });
    }
  }

  const baseConfig = JSON.parse(fs.readFileSync(path.join(WEB_ROOT, configFile), "utf8"));
  baseConfig.ci.upload.outputDir = outputDir;
  const tmpConfigPath = path.join(os.tmpdir(), `lhci-${name}-${process.pid}.json`);
  fs.writeFileSync(tmpConfigPath, JSON.stringify(baseConfig, null, 2), "utf8");

  const lhciBin = path.join(WEB_ROOT, "node_modules", ".bin", process.platform === "win32" ? "lhci.cmd" : "lhci");
  console.log(`\n=== Lighthouse CI: ${name.toUpperCase()} (${configFile}, CHROME=${chromePath}) ===`);
  const env = { ...process.env, CHROME_PATH: chromePath };
  const result = spawnSync(lhciBin, ["autorun", `--config=${tmpConfigPath}`], {
    cwd: WEB_ROOT,
    env,
    stdio: "inherit",
    shell: process.platform === "win32",
  });

  // Also ensure readable JSON summary from filesystem output.
  const rows = summarizeReportDir(outputDir);
  fs.rmSync(tmpConfigPath, { force: true });

  console.log(`\n--- Median Summary (${name.toUpperCase()}) ---`);
  for (const r of rows) {
    console.log(
      `${r.url.padEnd(48)} perf=${r.perf} a11y=${r.a11y} bp=${r.bp} seo=${r.seo} lcp=${r.lcpMs}ms cls=${r.cls} tbt=${r.tbtMs}ms inp=${r.inpMs === null ? "n/a(lab)" : `${r.inpMs}ms`} (n=${r.runs})`,
    );
  }

  return { exitCode: result.status ?? 1, rows, outputDir };
}

const chromePath = resolveChromePath();
if (!chromePath) {
  console.error("No Chromium binary found from Playwright. Run `npx playwright install chromium` or set CHROME_PATH.");
  process.exit(1);
}

const onlyProfile = process.env.LHCI_PROFILE ?? "";
const profiles = [];
if (!onlyProfile || onlyProfile === "mobile") {
  profiles.push(runProfile("mobile", "lighthouserc.json", chromePath));
}
if (!onlyProfile || onlyProfile === "desktop") {
  profiles.push(runProfile("desktop", "lighthouserc.desktop.json", chromePath));
}

fs.mkdirSync(OUT_BASE, { recursive: true });
const summary = {
  generatedAt: new Date().toISOString(),
  label: LABEL || "current",
  chromePath,
  profiles: profiles.map((p, idx) => ({
    name: !onlyProfile ? (idx === 0 ? "mobile" : "desktop") : onlyProfile,
    exitCode: p.exitCode,
    outputDir: p.outputDir,
    rows: p.rows,
  })),
};
fs.writeFileSync(path.join(OUT_BASE, "summary.json"), JSON.stringify(summary, null, 2), "utf8");

const failed = profiles.some((p) => p.exitCode !== 0);
process.exit(failed ? 1 : 0);
