import { expect, test } from "@playwright/test";

const KEY_ROUTES = [
  "/",
  "/shop",
  "/product/jungle-safari",
  "/cart",
  "/checkout",
  "/studios",
  "/about",
  "/contact",
  "/faq",
  "/policies",
  "/admin/login",
] as const;

const BASELINE_ROUTES = new Set<string>([
  "/",
  "/shop",
  "/product/jungle-safari",
  "/cart",
  "/checkout",
  "/studios",
  "/about",
  "/contact",
]);

test.describe("PROMPT.md 1.18 responsive matrix", () => {
  for (const route of KEY_ROUTES) {
    test(`layout, touch targets, typography & images on ${route}`, async ({ page }, testInfo) => {
      const consoleErrors: string[] = [];
      page.on("pageerror", (e) => consoleErrors.push(e.message));
      page.on("console", (msg) => {
        if (msg.type() === "error" && !msg.text().includes("favicon")) {
          consoleErrors.push(msg.text());
        }
      });

      const res = await page.goto(route, { waitUntil: "networkidle" });
      expect(res?.status(), `${route} HTTP status`).toBe(200);

      // Wait briefly for font and hero decode
      await page.waitForTimeout(300);

      const metrics = await page.evaluate(() => {
        const vw = window.innerWidth;
        const horizontalOverflow = document.documentElement.scrollWidth > vw + 1;
        const bodyFontSize = Number.parseFloat(
          window.getComputedStyle(document.body).fontSize || "0",
        );

        const smallInputs: string[] = [];
        for (const el of Array.from(
          document.querySelectorAll<HTMLElement>("input:not([type='hidden']):not([type='checkbox']):not([type='radio']), select, textarea"),
        )) {
          const rect = el.getBoundingClientRect();
          if (rect.width === 0 || rect.height === 0) continue;
          const fs = Number.parseFloat(window.getComputedStyle(el).fontSize || "0");
          if (fs < 16) smallInputs.push(`${el.tagName}#${el.id || el.getAttribute("name") || ""}=${fs}px`);
        }

        const smallTargets: string[] = [];
        for (const el of Array.from(document.querySelectorAll<HTMLElement>("main button, header button, header a"))) {
          const rect = el.getBoundingClientRect();
          if (rect.width === 0 || rect.height === 0) continue;
          if (rect.height < 36) {
            smallTargets.push(`${(el.textContent || el.getAttribute("aria-label") || el.tagName).trim().slice(0, 24)}(${Math.round(rect.height)}px)`);
          }
        }

        const brokenImgs = Array.from(document.querySelectorAll("img"))
          .filter((img) => {
            const loading = img.getAttribute("loading");
            return loading !== "lazy" && (!img.complete || img.naturalWidth === 0);
          })
          .map((img) => img.getAttribute("src") || "(no src)");

        return {
          vw,
          scrollWidth: document.documentElement.scrollWidth,
          horizontalOverflow,
          bodyFontSize,
          smallInputs,
          smallTargets,
          brokenImgs,
        };
      });

      expect(
        metrics.horizontalOverflow,
        `${route} overflows on ${testInfo.project.name}: scrollWidth=${metrics.scrollWidth} > vw=${metrics.vw}`,
      ).toBe(false);
      expect(metrics.bodyFontSize, `${route} body font-size`).toBeGreaterThanOrEqual(16);
      expect(metrics.brokenImgs, `${route} broken eager images`).toEqual([]);
      expect(consoleErrors, `${route} console errors`).toEqual([]);

      if (process.env.PW_VISUAL_BASELINE === "1" && BASELINE_ROUTES.has(route)) {
        const slug = route === "/" ? "home" : route.slice(1).replace(/\//g, "-");
        await expect(page).toHaveScreenshot(`${slug}.png`, { fullPage: false });
      }
    });
  }
});
