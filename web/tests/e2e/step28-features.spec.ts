import { expect, test } from "@playwright/test";
import path from "node:path";

const SHOTS_DIR =
  "C:/Users/Apple/.gemini/antigravity/brain/2335c87f-c4d2-4455-a188-b552a3591006/scratch/step28";

test.describe("Step 28 feature gap closure", () => {
  test("Shoot Planner, Reviews, Quick Add, Recently Viewed, Newsletter, and default-off switches", async ({
    page,
    request,
  }) => {
    const apiBase = process.env.API_PUBLIC_URL || "http://localhost:8000";

    // 1. Verify COD & bulk discount are OFF by default in public settings
    const settingsRes = await request.get(`${apiBase}/api/v1/site-settings`);
    expect(settingsRes.ok()).toBeTruthy();
    const settings = (await settingsRes.json()) as Record<string, string>;
    expect(settings.cod_enabled).toBe("false");
    expect(settings.bulk_discount_enabled).toBe("false");

    // 2. Shoot Planner flow at 1360px
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/planner");
    await expect(page.getByRole("heading", { name: /plan the right size/i })).toBeVisible();
    await page.getByRole("button", { name: /maternity portraits/i }).click();
    await page.locator("#planner-width").fill("8");
    await page.locator("#planner-height").fill("8");
    await expect(page.getByText(/8 x 10 ft/i).first()).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "planner-1360.png"), fullPage: true });

    // Mobile Shoot Planner screenshot
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "planner-390.png"), fullPage: false });

    // 3. Verified-only Reviews page
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/reviews");
    await expect(page.getByRole("heading", { name: /customer reviews/i })).toBeVisible();
    await expect(page.getByText(/verified/i).first()).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "reviews-1360.png"), fullPage: false });

    // 4. Shop Quick Add size picker & footer double opt-in newsletter
    await page.goto("/shop");
    const firstCard = page.locator("article").first();
    const firstQuickAdd = firstCard.getByRole("button", { name: /quick add/i });
    await expect(firstQuickAdd).toBeVisible();
    await firstQuickAdd.click();
    await expect(firstCard.getByRole("button", { name: /\d+\s*x\s*\d+/i }).first()).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "shop-quick-add-1360.png"), fullPage: false });

    // Newsletter validation (requires consent box)
    const footer = page.locator("footer");
    await footer.getByPlaceholder("you@studio.com").fill("step28-test@example.test");
    await footer.getByRole("button", { name: /subscribe/i }).click();
    await expect(footer.getByRole("alert")).toContainText(/checkbox/i);

    // 5. Visit a real product page -> verify Recently Viewed records & displays on /shop
    const firstProductHref = await page.locator("article a[href^='/product/']").first().getAttribute("href");
    expect(firstProductHref).toBeTruthy();
    await page.goto(firstProductHref!);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForTimeout(300);

    await page.goto("/shop");
    await expect(page.getByRole("region", { name: /recently viewed backdrops/i })).toBeVisible();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "shop-390.png"), fullPage: false });

    // 6. Verify no horizontal overflow on /planner and /reviews at 390px
    for (const route of ["/planner", "/reviews"]) {
      await page.goto(route);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1,
      );
      expect(overflow, `Overflow detected on ${route} at 390px`).toBe(false);
    }
  });
});
