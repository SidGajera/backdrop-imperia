import { expect, test } from "@playwright/test";

/**
 * Step 8 Admin Panel E2E verification at desktop (1360x900) and mobile (390x844).
 *
 * Requires env vars supplied by the test runner:
 *   ADMIN_E2E_EMAIL, ADMIN_E2E_PASSWORD, ADMIN_E2E_TOTP_CODE (or recovery code)
 *
 * Skips cleanly when credentials are not injected in CI/local runs.
 */
const EMAIL = process.env.ADMIN_E2E_EMAIL || "";
const PASSWORD = process.env.ADMIN_E2E_PASSWORD || "";
const CODE = process.env.ADMIN_E2E_TOTP_CODE || "";
const SHOT_DIR = process.env.ADMIN_SHOT_DIR || "test-results/admin-shots";

for (const vp of [
  { name: "desktop-1360", width: 1360, height: 900 },
  { name: "mobile-390", width: 390, height: 844 },
]) {
  test(`admin login, key screens, and screenshots (${vp.name})`, async ({ page }) => {
    test.skip(!EMAIL || !PASSWORD || !CODE, "Set ADMIN_E2E_EMAIL/PASSWORD/TOTP_CODE to run.");
    await page.setViewportSize({ width: vp.width, height: vp.height });

    // 1. Login with 2FA code
    await page.goto("/admin/login");
    await page.getByLabel("Email").fill(EMAIL);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByLabel("Authenticator or recovery code").fill(CODE);
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(/\/admin$/);
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/dashboard-${vp.name}.png`, fullPage: true });

    // 2. Product edit screen
    await page.goto("/admin/products");
    await expect(page.getByRole("heading", { name: "Products" })).toBeVisible();
    await page.locator("table a", { hasText: /^(Edit|View)$/ }).first().click();
    await expect(page).toHaveURL(/\/admin\/products\/\d+/);
    await page.waitForSelector('input[id="p-name"]');
    await page.screenshot({ path: `${SHOT_DIR}/product-edit-${vp.name}.png`, fullPage: true });

    // 3. Media library
    await page.goto("/admin/media");
    await expect(page.getByRole("heading", { name: "Media library" })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/media-library-${vp.name}.png`, fullPage: true });

    // 4. Orders
    await page.goto("/admin/orders");
    await expect(page.getByRole("heading", { name: "Orders" })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/orders-${vp.name}.png`, fullPage: true });

    // 5. Enquiries
    await page.goto("/admin/enquiries");
    await expect(page.getByRole("heading", { name: "Enquiries" })).toBeVisible();
  });
}
