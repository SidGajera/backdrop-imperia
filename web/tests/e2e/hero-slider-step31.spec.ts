import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("Step 31 Hero Slider (PROMPT.md 1.30)", () => {
  for (const vp of [
    { name: "mobile-390", width: 390, height: 844 },
    { name: "tablet-768", width: 768, height: 1024 },
    { name: "desktop-1360", width: 1360, height: 900 },
  ]) {
    test(`renders cleanly with working controls and buttons at ${vp.name}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      const consoleErrors: string[] = [];
      page.on("console", (msg) => {
        if (msg.type() === "error") consoleErrors.push(msg.text());
      });

      await page.goto("/", { waitUntil: "networkidle" });
      const decline = page.getByRole("button", { name: "Decline" });
      if (await decline.isVisible().catch(() => false)) {
        await decline.click();
      }

      // Single h1 preserved
      expect(await page.locator("h1").count()).toBe(1);

      // No horizontal overflow
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBe(0);

      // Hero carousel exists and has at least 1 slide with eager LCP image
      const heroCarousel = page.locator(
        '[role="region"][aria-roledescription="carousel"][aria-label="Featured backdrops"]',
      );
      await expect(heroCarousel).toBeVisible();

      const slide1Img = heroCarousel.locator("#hero-slide-0 img").first();
      await expect(slide1Img).toBeVisible();
      expect(await slide1Img.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);

      // Action buttons inside slide 1
      const viewLink = heroCarousel.locator("#hero-slide-0 a", { hasText: "View backdrop" });
      const quickAddBtn = heroCarousel.locator("#hero-slide-0 button", { hasText: "Quick add" });
      const waLink = heroCarousel.locator("#hero-slide-0 a", { hasText: "Ask on WhatsApp" });
      await expect(viewLink).toBeVisible();
      await expect(quickAddBtn).toBeVisible();
      await expect(waLink).toBeVisible();

      // WhatsApp URL has https product URL
      const waHref = (await waLink.getAttribute("href")) || "";
      expect(waHref).toContain("wa.me");
      expect(waHref).toContain("http");

      // Tap targets >= 44px on slider controls
      const smallBtn = await heroCarousel.locator("button").evaluateAll((btns) =>
        btns
          .filter((b) => {
            const r = b.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && (r.width < 43 || r.height < 43);
          })
          .map((b) => b.textContent || b.getAttribute("aria-label")),
      );
      expect(smallBtn).toEqual([]);

      // Next arrow + chip tab sync + keyboard
      const nextBtn = heroCarousel.getByRole("button", { name: "Next featured backdrop" });
      if ((await nextBtn.count()) > 0) {
        await nextBtn.click();
        await page.waitForTimeout(450);
        await expect(heroCarousel.locator("#hero-tab-1")).toHaveAttribute(
          "aria-selected",
          "true",
        );

        // Keyboard Home jumps back to slide 0
        await heroCarousel.locator("#hero-tab-1").focus();
        await page.keyboard.press("Home");
        await page.waitForTimeout(450);
        await expect(heroCarousel.locator("#hero-tab-0")).toHaveAttribute(
          "aria-selected",
          "true",
        );
      }

      // Quick add opens size picker and adds item to bag
      await quickAddBtn.click();
      const sizeBtn = heroCarousel
        .locator("#hero-slide-0")
        .getByRole("button")
        .filter({ hasText: /\d+\s*x\s*\d+/i })
        .first();
      await expect(sizeBtn).toBeVisible();
      await sizeBtn.click();
      await expect(heroCarousel.locator("#hero-slide-0 [role='status']")).toContainText(
        /added .* to bag/i,
      );

      // View backdrop navigates cleanly to product page
      const href = await viewLink.getAttribute("href");
      expect(href).toMatch(/^\/product\//);
      await viewLink.click();
      await page.waitForURL(new RegExp(href!.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
      await expect(page.locator("h1").first()).toBeVisible();

      expect(consoleErrors).toEqual([]);
    });
  }

  test("passes axe accessibility checks on hero slider", async ({ page }) => {
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    const results = await new AxeBuilder({ page })
      .include('[aria-label="Featured backdrops"]')
      .analyze();
    const serious = results.violations.filter(
      (v) => v.impact === "serious" || v.impact === "critical",
    );
    expect(serious).toEqual([]);
  });

  test("respects prefers-reduced-motion", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    const heroCarousel = page.locator('[aria-label="Featured backdrops"]');
    await expect(heroCarousel).toBeVisible();
    await page.waitForTimeout(1500);
    await expect(heroCarousel.locator("#hero-tab-0")).toHaveAttribute("aria-selected", "true");
  });
});
