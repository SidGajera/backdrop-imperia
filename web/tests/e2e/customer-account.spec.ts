import { expect, test } from "@playwright/test";

const API_BASE = process.env.API_PUBLIC_URL || "http://localhost:8000";
const SHOT_DIR =
  "C:/Users/Apple/.gemini/antigravity/brain/2335c87f-c4d2-4455-a188-b552a3591006/scratch/step27-shots";

test.describe("Step 27 customer accounts E2E", () => {
  test("passwordless OTP sign-in, address add, sign out, delete account (1360 & 390)", async ({
    page,
    request,
  }) => {
    const email = `pw-cust-${Date.now()}@backdrop-test.invalid`;
    await request.delete(`${API_BASE}/api/v1/account/_test/mail-sink`);

    // 1. Verify popup modal opens directly from the header Account icon without leaving Home.
    await page.setViewportSize({ width: 1360, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /^account$/i }).click();
    const dialog = page.getByRole("dialog", { name: /^sign in$/i });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole("button", { name: /^send otp$/i })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/login_popup_modal_1360.png` });
    await dialog.locator('input[name="email"]').fill(email);
    await dialog.getByRole("button", { name: /^send otp$/i }).click();
    await expect(dialog.locator('input[name="code"]')).toBeVisible({ timeout: 10000 });

    const sinkRes = await request.get(
      `${API_BASE}/api/v1/account/_test/mail-sink?email=${encodeURIComponent(email)}`,
    );
    expect(sinkRes.status()).toBe(200);
    const sinkJson = (await sinkRes.json()) as { messages: Array<{ meta?: { code?: string } }> };
    const otpCode = sinkJson.messages[0]?.meta?.code;
    expect(otpCode).toMatch(/^\d{6}$/);

    await dialog.locator('input[name="code"]').fill(otpCode!);
    await dialog.getByRole("button", { name: /^sign in$/i }).click();
    // Stays on Home page and closes the modal cleanly!
    await expect(dialog).toBeHidden({ timeout: 10000 });
    expect(page.url()).toMatch(/\/$/);

    // Clicking Account icon again now goes straight to /account.
    await page.getByRole("button", { name: /^account$/i }).click();
    await page.waitForURL(/\/account$/, { timeout: 15000 });
    await expect(page.locator("h1")).toContainText(/hello/i);
    await page.screenshot({ path: `${SHOT_DIR}/account_dashboard_1360.png` });

    // 2. Add saved address.
    await page.getByRole("button", { name: /addresses/i }).click();
    await page.locator('input[name="recipient_name"]').fill("PW Buyer");
    await page.locator('input[name="phone"]').fill("9876543210");
    await page.locator('input[name="line1"]').fill("15 Dumas Road");
    await page.locator('input[name="pin_code"]').fill("395007");
    await page.getByRole("button", { name: /save address/i }).click();
    await expect(page.getByText("PW Buyer")).toBeVisible({ timeout: 10000 });

    // 3. Mobile 390px view check on Privacy & devices tab + delete account.
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: /privacy & devices/i }).click();
    await expect(page.getByText(/active devices/i)).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/account_security_390.png` });

    await page.getByRole("button", { name: /delete my account/i }).click();
    await page.getByRole("button", { name: /yes, permanently delete/i }).click();
    await page.waitForURL(/\/$/, { timeout: 15000 });
  });
});
