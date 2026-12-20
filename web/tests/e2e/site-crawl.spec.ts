import { expect, test, type Page } from "@playwright/test";

const STATIC_ROUTES = [
  "/",
  "/shop",
  "/shop?page=2",
  "/studios",
  "/custom",
  "/about",
  "/contact",
  "/faq",
  "/policies",
  "/guides",
  "/cart",
  "/admin/login",
];

async function assertHealthyPage(page: Page, route: string): Promise<string[]> {
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  const hydrationWarnings: string[] = [];

  const onConsole = (msg: { type: () => string; text: () => string }) => {
    const txt = msg.text();
    if (msg.type() === "error") {
      // Ignore expected 401 on /admin/auth/me or consent-blocked analytics noise
      if (txt.includes("/api/v1/admin/auth/me")) return;
      consoleErrors.push(txt);
    }
    if (/hydrat|did not match|server-rendered html/i.test(txt)) {
      hydrationWarnings.push(txt);
    }
  };
  const onResponse = (resp: { status: () => number; url: () => string }) => {
    const status = resp.status();
    const url = resp.url();
    if (status >= 400 && !url.includes("/api/v1/admin/auth/me") && !url.includes("/api/v1/redirects/lookup")) {
      failedRequests.push(`${status} ${url}`);
    }
  };

  page.on("console", onConsole);
  page.on("response", onResponse);

  try {
    const response = await page.goto(route, { waitUntil: "load" });
    expect(response, `No HTTP response for ${route}`).not.toBeNull();
    const status = response!.status();
    expect(status, `Bad HTTP status on ${route}: ${status}`).toBeLessThan(400);

    // Dismiss consent banner cleanly if visible
    const decline = page.getByRole("button", { name: "Decline" });
    if (await decline.isVisible({ timeout: 1000 }).catch(() => false)) {
      await decline.click();
    }

    // Exactly one h1
    await expect(page.locator("h1")).toHaveCount(1);

    // Scroll through page so lazy-loaded below-the-fold images & footer logo actually load
    await page.evaluate(async () => {
      const step = Math.max(400, window.innerHeight * 0.75);
      for (let y = 0; y <= document.body.scrollHeight; y += step) {
        window.scrollTo(0, y);
        await new Promise((r) => setTimeout(r, 80));
      }
      window.scrollTo(0, document.body.scrollHeight);
      const imgs = Array.from(document.querySelectorAll("img"));
      await Promise.all(
        imgs.map((img) => {
          if (img.complete) return Promise.resolve();
          return new Promise<void>((resolve) => {
            const timer = setTimeout(resolve, 6000);
            img.addEventListener("load", () => { clearTimeout(timer); resolve(); }, { once: true });
            img.addEventListener("error", () => { clearTimeout(timer); resolve(); }, { once: true });
          });
        }),
      );
      window.scrollTo(0, 0);
    });
    const imgChecks = await page.evaluate(() => {
      const imgs = Array.from(document.querySelectorAll("img"));
      return imgs.map((img) => ({
        alt: img.alt,
        src: img.currentSrc || img.src,
        complete: img.complete,
        naturalWidth: img.naturalWidth,
        visible: img.getBoundingClientRect().width > 0 && img.getBoundingClientRect().height > 0,
      }));
    });
    const brokenImages = imgChecks.filter((i) => i.visible && (!i.complete || i.naturalWidth === 0));
    expect(brokenImages, `Broken visible images on ${route}: ${JSON.stringify(brokenImages)}`).toEqual([]);

    // Storefront header and footer logos must exist and load with naturalWidth > 0.
    // /admin uses its own isolated layout without storefront chrome.
    if (!route.startsWith("/admin")) {
      const headerLogoOk = await page.evaluate(() => {
        const img = document.querySelector("header img") as HTMLImageElement | null;
        return Boolean(img && img.complete && img.naturalWidth > 0);
      });
      expect(headerLogoOk, `Header logo missing or broken on ${route}`).toBe(true);

      const footerLogoOk = await page.evaluate(() => {
        const img = document.querySelector("footer img") as HTMLImageElement | null;
        return Boolean(img && img.complete && img.naturalWidth > 0);
      });
      expect(footerLogoOk, `Footer logo missing or broken on ${route}`).toBe(true);
    }

    expect(hydrationWarnings, `Hydration warnings on ${route}: ${hydrationWarnings.join(" | ")}`).toEqual([]);
    expect(consoleErrors, `Console errors on ${route}: ${consoleErrors.join(" | ")}`).toEqual([]);
    expect(failedRequests, `Failed requests on ${route}: ${failedRequests.join(" | ")}`).toEqual([]);

    // Collect internal links for link checker
    const hrefs = await page.evaluate(() =>
      Array.from(document.querySelectorAll("a[href]"))
        .map((a) => a.getAttribute("href") || "")
        .filter((h) => h.startsWith("/") && !h.startsWith("//") && !h.startsWith("/api/")),
    );
    return hrefs;
  } finally {
    page.off("console", onConsole);
    page.off("response", onResponse);
  }
}

test.describe("Site crawl, logos, images, and link integrity", () => {
  for (const vp of [
    { name: "desktop-1360", width: 1360, height: 900 },
    { name: "mobile-390", width: 390, height: 844 },
  ]) {
    test(`crawls key routes, sitemap sample, and links at ${vp.name}`, async ({ page, request }) => {
      test.setTimeout(180_000);
      await page.setViewportSize({ width: vp.width, height: vp.height });

      const discovered = new Set<string>();
      for (const route of STATIC_ROUTES) {
        const links = await assertHealthyPage(page, route);
        for (const l of links) {
          const clean = l.split("#")[0] || "/";
          discovered.add(clean);
        }
      }

      // Check sitemap.xml returns valid URLs and sample collections + guides
      const sitemapRes = await request.get("/sitemap.xml");
      expect(sitemapRes.status()).toBe(200);
      const xml = await sitemapRes.text();
      const locMatches = Array.from(xml.matchAll(/<loc>([^<]+)<\/loc>/g)).map((m) => m[1] ?? "");
      expect(locMatches.length).toBeGreaterThan(5);

      for (const loc of locMatches) {
        try {
          const u = new URL(loc);
          if (u.pathname.startsWith("/collections/") || u.pathname.startsWith("/guides/")) {
            discovered.add(u.pathname);
          }
        } catch {
          // Ignore non-URL strings
        }
      }

      // Verify first 10 products from /shop click through cleanly (wait past loading skeleton)
      await page.goto("/shop", { waitUntil: "load" });
      await expect(page.locator("h1")).toHaveCount(1);
      await expect(page.locator('main a[href^="/product/"]').first()).toBeVisible();
      const productHrefs = await page.evaluate(() => {
        const anchors = Array.from(document.querySelectorAll('main a[href^="/product/"]'));
        return Array.from(new Set(anchors.map((a) => a.getAttribute("href") || ""))).slice(0, 10);
      });
      expect(productHrefs.length).toBeGreaterThanOrEqual(6);

      for (const href of productHrefs) {
        await assertHealthyPage(page, href);
        await expect(page.getByRole("button", { name: /Add to bag|Currently unavailable/i }).first()).toBeVisible();
      }

      // Check all discovered internal links return < 400 (no 404 or 5xx)
      const uniqueLinks = Array.from(discovered).slice(0, 80);
      for (const link of uniqueLinks) {
        const res = await request.get(link);
        expect(res.status(), `Broken internal link ${link}: ${res.status()}`).toBeLessThan(400);
      }
    });
  }
});
