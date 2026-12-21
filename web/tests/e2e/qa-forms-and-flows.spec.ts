import { expect, test } from "@playwright/test";

const SCREENSHOT_DIR =
  "C:/Users/Apple/.gemini/antigravity/brain/2335c87f-c4d2-4455-a188-b552a3591006/scratch/step25-shots";

test.describe("Step 25 full functional QA: forms, errors, browse, cart, checkout", () => {
  test("custom brief form: bare +91, invalid phone, API 500, and valid submit", async ({ page }) => {
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/custom", { waitUntil: "networkidle" });

    // 1. Bare +91 screenshot case: must show plain field message, NO raw JSON/urn:backdrop.
    await page.getByRole("button", { name: /send this brief on whatsapp/i }).click();
    const phoneInput = page.locator('input[name="phone"]');
    await expect(phoneInput).toHaveAttribute("aria-invalid", "true");
    await expect(phoneInput).toBeFocused();
    await expect(page.getByText(/enter your 10 digit whatsapp number/i).first()).toBeVisible();
    const bodyText1 = await page.locator("main").innerText();
    expect(bodyText1).not.toContain("urn:backdrop:");
    expect(bodyText1).not.toContain("String should have");
    await page.screenshot({ path: `${SCREENSHOT_DIR}/custom_empty_prefix_after.png` });

    // 2. Invalid phone (too short / wrong start digit).
    await phoneInput.fill("+91 12345");
    await page.getByRole("button", { name: /send this brief on whatsapp/i }).click();
    await expect(phoneInput).toHaveAttribute("aria-invalid", "true");
    await expect(page.getByText(/enter your 10 digit whatsapp number/i).first()).toBeVisible();
    await page.screenshot({ path: `${SCREENSHOT_DIR}/custom_invalid_phone_after.png` });

    // 3. Simulated 500 server failure: friendly message + small reference ID, NO raw JSON.
    await page.route("**/api/v1/enquiries/custom", async (route) => {
      await route.fulfill({
        status: 500,
        contentType: "application/problem+json",
        headers: { "x-request-id": "req-qa-500-test" },
        body: JSON.stringify({
          type: "urn:backdrop:error:internal_error",
          status: 500,
          code: "internal_error",
          detail: "Internal traceback leaked here",
          request_id: "req-qa-500-test",
        }),
      });
    });
    await phoneInput.fill("98765 43210");
    await page.getByRole("button", { name: /send this brief on whatsapp/i }).click();
    await expect(page.locator('main [role="alert"]').first()).toContainText(/something went wrong/i);
    await expect(page.locator("main")).toContainText("req-qa-500-test");
    expect(await page.locator("main").innerText()).not.toContain("traceback");
    await page.unroute("**/api/v1/enquiries/custom");

    // 4. Real valid submission saves to MySQL and shows confirmation + WhatsApp link.
    await page.getByRole("button", { name: /send this brief on whatsapp/i }).click();
    await expect(page.locator('main [role="status"]').first()).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole("link", { name: /continue on whatsapp/i })).toHaveAttribute(
      "href",
      /wa\.me\/919818535326/,
    );
    await page.screenshot({ path: `${SCREENSHOT_DIR}/custom_valid_after.png` });
  });

  test("contact and studio enquiry forms validate cleanly and submit", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });

    // Contact form: bare +91 rejected with plain error.
    await page.goto("/contact", { waitUntil: "networkidle" });
    await page.locator('input[name="name"]').fill("QA Contact");
    await page.locator('textarea[name="message"]').fill("Checking custom backdrop options.");
    await page.getByRole("button", { name: /send on whatsapp/i }).click();
    await expect(page.locator('input[name="phone"]')).toHaveAttribute("aria-invalid", "true");
    expect(await page.locator("main").innerText()).not.toContain("urn:backdrop:");

    // Valid contact submit.
    await page.locator('input[name="phone"]').fill("09876543210");
    await page.getByRole("button", { name: /send on whatsapp/i }).click();
    await expect(page.locator('main [role="status"]').first()).toBeVisible({ timeout: 15000 });

    // Studio enquiry form: bare +91 rejected, then valid submit.
    await page.goto("/studios", { waitUntil: "networkidle" });
    await page.locator('input[name="name"]').fill("QA Studio");
    await page.getByRole("button", { name: /send studio enquiry/i }).click();
    await expect(page.locator('input[name="phone"]')).toHaveAttribute("aria-invalid", "true");
    await page.locator('input[name="phone"]').fill("9876543210");
    await page.getByRole("button", { name: /send studio enquiry/i }).click();
    await expect(page.locator('main [role="status"]').first()).toBeVisible({ timeout: 15000 });
  });

  test("browse, search, add to bag, cart qty, checkout validation, test payment & invoice", async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width: 1360, height: 900 });

    // Shop browse + click first product.
    await page.goto("/shop", { waitUntil: "networkidle" });
    const firstCard = page.locator('a[href^="/product/"]').first();
    await expect(firstCard).toBeVisible();
    await firstCard.click();
    await page.waitForURL(/\/product\//);
    await expect(page.locator("h1")).toBeVisible();

    // Add to bag via api-client.
    await page.getByRole("button", { name: /add to bag/i }).first().click();
    await expect(page.locator('main [role="status"]').first()).toContainText(/added/i, {
      timeout: 15000,
    });

    // Cart page loads item & proceeds to checkout.
    await page.goto("/cart", { waitUntil: "networkidle" });
    await expect(page.getByRole("link", { name: /^checkout$/i })).toBeVisible();
    await page.getByRole("link", { name: /^checkout$/i }).click();
    await page.waitForURL(/\/checkout/);

    // Bare +91 at checkout shows plain field error, no raw JSON.
    await page.locator('input[name="customer_name"]').fill("QA Buyer");
    await page.locator('input[name="address_line1"]').fill("12 Ring Road, Surat");
    await page.getByRole("button", { name: /place order/i }).click();
    await expect(page.locator('input[name="customer_phone"]')).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(await page.locator("main").innerText()).not.toContain("urn:backdrop:");

    // Complete test checkout -> Razorpay simulator -> confirmation -> invoice PDF 200.
    await page.locator('input[name="customer_phone"]').fill("9876543210");
    await page.locator('input[name="customer_email"]').fill("qa@example.com");
    await page.getByRole("button", { name: /place order/i }).click();
    await expect(page.getByRole("button", { name: /simulate successful payment/i })).toBeVisible({
      timeout: 15000,
    });
    await page.getByRole("button", { name: /simulate successful payment/i }).click();
    await page.waitForURL(/\/confirmed\?order=/, { timeout: 15000 });
    await expect(page.locator("h1")).toContainText(/thank you/i);

    const invoiceLink = page.getByRole("link", { name: /invoice/i }).first();
    const href = await invoiceLink.getAttribute("href");
    if (href) {
      const pdfRes = await request.get(href);
      expect(pdfRes.status()).toBe(200);
      expect(pdfRes.headers()["content-type"]).toContain("pdf");
    }
  });

  test("static content, feeds, sitemap, robots, llms.txt, RSS, and 404 return expected codes", async ({
    request,
  }) => {
    for (const p of [
      "/",
      "/shop",
      "/studios",
      "/custom",
      "/about",
      "/contact",
      "/faq",
      "/policies",
      "/guides",
      "/sitemap.xml",
      "/robots.txt",
      "/feeds/google-merchant.xml",
      "/feeds/meta-catalog.xml",
      "/guides/feed.xml",
      "/llms.txt",
    ]) {
      const res = await request.get(p);
      expect(res.status(), `${p} should return 200`).toBe(200);
    }
    const notFoundRes = await request.get("/this-page-definitely-does-not-exist-qa");
    expect(notFoundRes.status()).toBe(404);
  });
});
