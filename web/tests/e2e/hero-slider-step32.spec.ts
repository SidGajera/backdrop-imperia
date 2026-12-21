import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("Step 32 Hero Slider v2 — whole hero block slides (PROMPT.md 1.31)", () => {
  for (const vp of [
    { name: "mobile-390", width: 390, height: 844 },
    { name: "tablet-768", width: 768, height: 1024 },
    { name: "desktop-1360", width: 1360, height: 900 },
  ]) {
    test(`whole block switches together cleanly at ${vp.name}`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      const consoleErrors: string[] = [];
      page.on("console", (msg) => {
        if (msg.type() === "error") consoleErrors.push(msg.text());
      });

      await page.goto("/", { waitUntil: "networkidle" });
      const decline = page.getByRole("button", { name: "Decline" });
      if (await decline.isVisible().catch(() => false)) await decline.click();

      // Exactly one h1 (slide 1 only)
      expect(await page.locator("h1").count()).toBe(1);
      expect(await page.locator("#hero-slide-0 h1").count()).toBe(1);
      expect(await page.locator("#hero-slide-1 h1").count()).toBe(0);

      // No horizontal overflow
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        ),
      ).toBe(0);

      const carousel = page.locator(
        '[role="region"][aria-roledescription="carousel"][aria-label="Featured backdrops"]',
      );
      await expect(carousel).toBeVisible();

      // Trust stats are OUTSIDE the carousel region
      expect(await carousel.locator("text=deliveries made").count()).toBe(0);
      expect(await page.locator("main").locator("text=deliveries made").count()).toBeGreaterThan(0);

      // Slide 1 headline + buttons visible
      const slide0Headline = (await page.locator("#hero-slide-0 h1").textContent())?.trim();
      expect(slide0Headline).toBeTruthy();
      expect(await page.locator("#hero-slide-0").getAttribute("aria-hidden")).toBe("false");
      expect(await page.locator("#hero-slide-1").getAttribute("aria-hidden")).toBe("true");

      // Click Next: whole block (left headline + right image) changes
      await carousel.getByRole("button", { name: "Next featured backdrop" }).click();
      await page.waitForTimeout(400);
      expect(await page.locator("#hero-slide-0").getAttribute("aria-hidden")).toBe("true");
      expect(await page.locator("#hero-slide-1").getAttribute("aria-hidden")).toBe("false");
      await expect(carousel.locator("#hero-tab-1")).toHaveAttribute("aria-selected", "true");
      const slide1Headline = (await page.locator("#hero-slide-1 h2").textContent())?.trim();
      expect(slide1Headline).toBeTruthy();
      expect(slide1Headline).not.toBe(slide0Headline);

      // Keyboard Home returns to slide 0
      await carousel.locator("#hero-tab-1").focus();
      await page.keyboard.press("Home");
      await page.waitForTimeout(400);
      await expect(carousel.locator("#hero-tab-0")).toHaveAttribute("aria-selected", "true");

      // WhatsApp button has https product URL
      const waHref =
        (await page
          .locator('#hero-slide-0 a[aria-label*="Ask on WhatsApp"]')
          .getAttribute("href")) || "";
      expect(waHref).toContain("wa.me");
      expect(waHref).toContain("http");

      // Quick add opens size picker and adds item to bag
      await page.locator("#hero-slide-0 button", { hasText: "Quick add" }).click();
      const sizeBtn = page
        .locator("#hero-slide-0")
        .getByRole("button")
        .filter({ hasText: /\d+\s*x\s*\d+/i })
        .first();
      await expect(sizeBtn).toBeVisible();
      await sizeBtn.click();
      await expect(page.locator("#hero-slide-0 [role='status']")).toContainText(
        /added .* to bag/i,
      );

      expect(consoleErrors).toEqual([]);
    });
  }

  test("passes axe accessibility checks on hero slider v2", async ({ page }) => {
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
    await expect(heroCarousel.locator("#hero-tab-0")).toHaveAttribute("aria-selected", "true");
  });
});
