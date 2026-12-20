import { expect, test } from "@playwright/test";
import { generateTotpCode } from "./helpers";

test.describe("Admin authentication with TOTP 2FA", () => {
  test("logs in with Argon2id password and valid 6-digit TOTP code", async ({ page }) => {
    const email = process.env.E2E_ADMIN_EMAIL;
    const password = process.env.E2E_ADMIN_PASSWORD;
    const totpSecret = process.env.E2E_ADMIN_TOTP_SECRET;

    test.skip(
      !email || !password || !totpSecret,
      "Set E2E_ADMIN_EMAIL, E2E_ADMIN_PASSWORD, and E2E_ADMIN_TOTP_SECRET to run admin 2FA login test.",
    );

    await page.goto("/admin/login");
    await expect(
      page.getByRole("heading", { level: 1, name: /Sign in with 2FA/i }),
    ).toBeVisible();

    const code = generateTotpCode(totpSecret!);
    await page.getByLabel("Email").fill(email!);
    await page.getByLabel("Password").fill(password!);
    await page.getByLabel(/Authenticator code/i).fill(code);
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(/\/admin$/);
    await expect(page.getByText(email!)).toBeVisible();
    await expect(page.getByRole("button", { name: /^Products/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /^Orders/i })).toBeVisible();
  });
});
