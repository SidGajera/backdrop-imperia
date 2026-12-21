import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";

const ROOT = path.resolve(__dirname, "../../..");
const SHOTS_DIR = path.join(ROOT, "tests", "baseline");
const OUT_JSON = path.join(ROOT, "docs", ".baseline_crawl.tmp.json");

const PAGE_TYPES: Array<{ name: string; route: string }> = [
  { name: "home", route: "/" },
  { name: "shop", route: "/shop" },
  { name: "collection-newborn", route: "/collections/newborn" },
  { name: "cart", route: "/cart" },
  { name: "checkout", route: "/checkout" },
  { name: "studios", route: "/studios" },
  { name: "custom", route: "/custom" },
  { name: "about", route: "/about" },
  { name: "contact", route: "/contact" },
  { name: "faq", route: "/faq" },
  { name: "policies", route: "/policies" },
  { name: "guides", route: "/guides" },
  { name: "planner", route: "/planner" },
  { name: "reviews", route: "/reviews" },
  { name: "account-login", route: "/account/login" },
  { name: "admin-login", route: "/admin/login" },
];

test("Collect Step 29 baseline screenshots and crawl metrics", async ({ page, request }) => {
  test.setTimeout(180_000);
  fs.mkdirSync(SHOTS_DIR, { recursive: true });

  // Discover one real product URL from /shop
  await page.setViewportSize({ width: 1360, height: 900 });
  await page.goto("/shop", { waitUntil: "domcontentloaded" });
  const productHref = await page
    .locator("article a[href^='/product/']")
    .first()
    .getAttribute("href");
  const targets = [...PAGE_TYPES];
  if (productHref) {
    targets.splice(3, 0, { name: "product", route: productHref });
  }

  const consoleErrors: Array<{ route: string; viewport: number; text: string }> = [];
  const brokenImages: Array<{ route: string; viewport: number; src: string }> = [];
  const failedRequests: Array<{ route: string; viewport: number; url: string; status: number }> = [];
  const internalLinks = new Set<string>();
  const screenshots: Record<string, { path: string; bytes: number; sha256: string }> = {};
  const routeStatuses: Record<string, number> = {};

  for (const width of [1360, 390]) {
    const height = width === 390 ? 844 : 900;
    await page.setViewportSize({ width, height });

    for (const target of targets) {
      page.removeAllListeners("console");
      page.removeAllListeners("response");

      page.on("console", (msg) => {
        if (msg.type() === "error") {
          consoleErrors.push({ route: target.route, viewport: width, text: msg.text() });
        }
      });
      page.on("response", (res) => {
        if (res.status() >= 400 && !res.url().includes("/api/v1/account/me")) {
          failedRequests.push({
            route: target.route,
            viewport: width,
            url: res.url(),
            status: res.status(),
          });
        }
      });

      const resp = await page.goto(target.route, { waitUntil: "networkidle" }).catch(() =>
        page.goto(target.route, { waitUntil: "domcontentloaded" }),
      );
      if (width === 1360) {
        routeStatuses[target.route] = resp?.status() ?? 0;
      }

      const imgs = await page.evaluate(() =>
        Array.from(document.querySelectorAll("img"))
          .filter((img) => img.complete && img.naturalWidth === 0)
          .map((img) => img.getAttribute("src") || img.alt || "unknown"),
      );
      for (const src of imgs) {
        brokenImages.push({ route: target.route, viewport: width, src });
      }

      if (width === 1360 && target.route !== "/admin/login") {
        const hrefs = await page.evaluate(() =>
          Array.from(document.querySelectorAll("a[href]"))
            .map((a) => a.getAttribute("href") || "")
            .filter((h) => h.startsWith("/") && !h.startsWith("//") && !h.startsWith("/admin")),
        );
        for (const h of hrefs) {
          const clean = h.split("#")[0]?.split("?")[0] || "/";
          if (clean.length < 120) internalLinks.add(clean);
        }
      }

      const fileName = `${target.name}-${width}.png`;
      const outPath = path.join(SHOTS_DIR, fileName);
      await page.screenshot({ path: outPath, fullPage: false });
      const buf = fs.readFileSync(outPath);
      screenshots[fileName] = {
        path: `tests/baseline/${fileName}`,
        bytes: buf.length,
        sha256: crypto.createHash("sha256").update(buf).digest("hex"),
      };
    }
  }

  // Check sampled internal links (up to 40 unique paths)
  const brokenLinks: Array<{ path: string; status: number }> = [];
  for (const link of Array.from(internalLinks).slice(0, 40)) {
    const r = await request.get(link);
    if (r.status() >= 400) {
      brokenLinks.push({ path: link, status: r.status() });
    }
  }

  fs.writeFileSync(
    OUT_JSON,
    JSON.stringify(
      {
        pages_crawled: targets.length,
        route_statuses: routeStatuses,
        crawl_summary: {
          console_errors: consoleErrors.length,
          broken_images: brokenImages.length,
          broken_links: brokenLinks.length,
          failed_requests: failedRequests.length,
        },
        console_errors: consoleErrors,
        broken_images: brokenImages,
        broken_links: brokenLinks,
        failed_requests: failedRequests,
        screenshots,
      },
      null,
      2,
    ),
  );

  expect(targets.length).toBeGreaterThan(10);
});
