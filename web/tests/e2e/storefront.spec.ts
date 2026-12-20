import { expect, test } from "@playwright/test";

test.describe("Storefront end-to-end flow", () => {
  test("browse, filter, paginate, add to bag, Razorpay test checkout, order confirmation", async ({
    page,
  }) => {
    // 1. Browse home page
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const declineBtn = page.getByRole("button", { name: "Decline" });
    await expect(declineBtn).toBeVisible();
    await declineBtn.click();

    // Navigate to shop
    await page
      .getByRole("navigation", { name: "Primary navigation" })
      .getByRole("link", { name: "Shop" })
      .click();
    await expect(page).toHaveURL(/\/shop/);
    await expect(page.getByText(/showing 1/i)).toBeVisible();

    // 2. Paginate to page 2
    await page.getByRole("link", { name: "2", exact: true }).click();
    await expect(page).toHaveURL(/page=2/);
    await expect(page.getByText(/showing 7/i)).toBeVisible();

    // Return to page 1 and filter by occasion = Birthday
    await page.goto("/shop");
    await page.getByLabel(/Birthday/).first().click();
    await expect(page).toHaveURL(/occasion=birthday/i);
    await expect(page.getByLabel(/Birthday/).first()).toBeChecked();
    await expect(page.getByLabel("Active filters")).toBeVisible();

    // 3. Open Jungle Safari product detail page
    await page.getByRole("link", { name: /Jungle Safari/i }).first().click();
    await expect(page).toHaveURL(/\/product\/jungle-safari/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Jungle Safari" }),
    ).toBeVisible();

    // Select 6 x 8 ft variant and add to bag
    await page.getByRole("button", { name: "6 x 8 ft" }).click();
    await page.getByRole("button", { name: "Add to bag" }).click();
    await expect(page.getByRole("status")).toContainText("Jungle Safari");

    // 4. View bag
    await page.getByRole("link", { name: "View your bag" }).click();
    await expect(page).toHaveURL(/\/cart/);
    await expect(page.getByText("Jungle Safari")).toBeVisible();
    await expect(page.getByText("6 x 8 ft")).toBeVisible();

    // 5. Checkout in Razorpay test mode
    await page.getByRole("link", { name: /proceed to checkout|checkout/i }).first().click();
    await expect(page).toHaveURL(/\/checkout/);

    await page.getByLabel("Full name").fill("E2E Test Customer");
    await page.getByLabel("WhatsApp number").fill("+919876543210");
    await page.getByLabel("Address").fill("101 Test Studio Road, Katargam");
    await page.getByLabel("City").fill("Surat");
    await page.getByLabel("State").fill("Gujarat");
    await page.getByLabel("PIN code").fill("395004");

    await page.getByRole("button", { name: "Place order" }).click();
    await expect(page.getByText("Razorpay test mode simulator")).toBeVisible();

    // Complete simulated Razorpay HMAC-SHA256 verification
    await page.getByRole("button", { name: "Simulate successful payment" }).click();

    // 6. Order confirmation page
    await expect(page).toHaveURL(/\/confirmed\?order=BI[A-Z0-9]+/);
    await expect(
      page.getByRole("heading", { level: 1, name: /Thank you/i }),
    ).toBeVisible();
    await expect(page.getByText("paid", { exact: true })).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Download GST invoice/i }),
    ).toBeVisible();
  });
});
