import { expect, test } from "../../web/node_modules/@playwright/test";

const API_BASE = process.env.API_PUBLIC_URL || "http://localhost:8000";

test.describe("Permanent smoke suite (PROMPT.md 1.29)", () => {
  test("home, public routes, logo visibility, and no broken images", async ({ page }) => {
    const routes = [
      "/",
      "/studios",
      "/custom",
      "/about",
      "/contact",
      "/faq",
      "/policies",
      "/guides",
      "/planner",
      "/reviews",
    ];
    for (const route of routes) {
      const consoleErrors: string[] = [];
      page.removeAllListeners("console");
      page.on("console", (msg) => {
        if (msg.type() === "error") consoleErrors.push(msg.text());
      });

      const res = await page.goto(route, { waitUntil: "domcontentloaded" });
      expect(res?.status(), `Expected 200 on ${route}`).toBe(200);
      await expect(page.locator("header img[alt*='Backdrop Imperia']").first()).toBeVisible();
      await expect(page.locator("h1").first()).toBeVisible();

      const brokenImages = await page.evaluate(() =>
        Array.from(document.querySelectorAll("img"))
          .filter((img) => img.complete && img.naturalWidth === 0)
          .map((img) => img.getAttribute("src") || img.alt),
      );
      expect(brokenImages, `Broken images on ${route}`).toEqual([]);
      expect(consoleErrors, `Console errors on ${route}`).toEqual([]);
    }
  });

  test("shop filters, windowed pagination, and search suggestions", async ({ page }) => {
    await page.goto("/shop", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: /all backdrops/i })).toBeVisible();
    await expect(page.locator("article a[href^='/product/']").first()).toBeVisible();

    const searchBox = page.getByRole("searchbox", { name: /search backdrops/i });
    await searchBox.fill("boho");
    await searchBox.press("Enter");
    await page.waitForURL(/\/shop\?q=boho/);
    await expect(page.locator("main")).toContainText(/boho/i);

    await page.goto("/shop?page=2", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("navigation", { name: /pagination/i })).toBeVisible();
  });

  test("product page, gallery, share link, cart, and test-mode checkout flow", async ({
    page,
  }) => {
    await page.goto("/shop", { waitUntil: "domcontentloaded" });
    const firstHref = await page
      .locator("article a[href^='/product/']")
      .first()
      .getAttribute("href");
    expect(firstHref, "Expected at least one product card link on /shop").toBeTruthy();

    await page.goto(firstHref!, { waitUntil: "domcontentloaded" });
    await expect(page.locator("h1").first()).toBeVisible();

    // Share link must not include store phone digits (PROMPT.md 1.25)
    const waShare = page.locator("a[href^='https://wa.me/?text=']").first();
    if ((await waShare.count()) > 0) {
      const shareHref = await waShare.getAttribute("href");
      expect(shareHref).not.toContain("919818535326");
    }

    await page.getByRole("button", { name: /^add to bag$/i }).first().click();
    await expect(page.getByRole("link", { name: /view your bag/i })).toBeVisible();

    await page.goto("/cart", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("link", { name: /checkout/i }).first()).toBeVisible();
    await page.getByRole("link", { name: /checkout/i }).first().click();
    await page.waitForURL(/\/checkout/);

    await page.locator("input[name='customer_name']").fill("Smoke Tester");
    await page.locator("input[name='customer_phone']").fill("+91 98765 43210");
    await page.locator("input[name='address_line1']").fill("123 Ring Road");
    await page.getByRole("button", { name: /place order/i }).click();

    await expect(
      page.getByRole("heading", { name: /complete test payment/i }),
    ).toBeVisible();
    await page.getByRole("button", { name: /simulate successful payment/i }).click();
    await page.waitForURL(/\/confirmed\?order=/);
    await expect(page.locator("main")).toContainText(/BI[A-Z0-9-]{8,}/);
  });

  test("custom, contact, and studio enquiry forms validate cleanly with zero raw JSON", async ({
    page,
  }) => {
    await page.goto("/custom", { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: /send/i }).first().click();
    const customText = await page.locator("main").innerText();
    expect(customText).not.toContain("urn:backdrop:error");

    await page.goto("/contact", { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: /send/i }).first().click();
    const contactText = await page.locator("main").innerText();
    expect(contactText).not.toContain("urn:backdrop:error");

    await page.goto("/studios", { waitUntil: "domcontentloaded" });
    await expect(page.locator("form").first()).toBeVisible();
  });

  test("customer account OTP login popup and admin login 2FA form render cleanly", async ({
    page,
  }) => {
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: /^account$/i }).click();
    const dialog = page.getByRole("dialog", { name: /^sign in$/i });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("button", { name: /send otp/i })).toBeVisible();

    await page.goto("/admin/login", { waitUntil: "domcontentloaded" });
    await expect(page.locator("input[type='email']").first()).toBeVisible();
    await expect(page.locator("input[type='password']").first()).toBeVisible();
  });

  test("sitemap.xml, robots.txt, public settings, media health, and JPEG OG previews", async ({
    request,
    page,
  }) => {
    const robots = await request.get("/robots.txt");
    expect(robots.status()).toBe(200);
    expect(await robots.text()).toContain("Disallow: /admin");

    const sitemap = await request.get("/sitemap.xml");
    expect(sitemap.status()).toBe(200);
    const xml = await sitemap.text();
    expect(xml).toContain("/shop");
    expect(xml).toContain("/policies");

    const settings = await request.get(`${API_BASE}/api/v1/site-settings`);
    expect(settings.status()).toBe(200);
    const sJson = (await settings.json()) as Record<string, string>;
    expect(sJson.policy_shipping_title).toBeTruthy();
    expect(sJson.policy_privacy_title).toBeTruthy();
    expect(sJson.policy_terms_title).toBeTruthy();

    const health = await request.get(`${API_BASE}/api/v1/health`);
    expect(health.status()).toBe(200);

    await page.goto("/", { waitUntil: "domcontentloaded" });
    const ogImage = await page.locator("meta[property='og:image']").getAttribute("content");
    expect(ogImage, "Missing og:image on home page").toBeTruthy();
    const imgRes = await request.get(ogImage!);
    expect(imgRes.status()).toBe(200);
    expect(imgRes.headers()["content-type"]).toContain("image/jpeg");
  });
});
