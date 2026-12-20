import { expect, test } from "@playwright/test";

test.describe("Error handling and resilience", () => {
  test("404 page renders branded copy, crafted icon, and no stack trace", async ({ page }) => {
    const res = await page.goto("/definitely-missing-route-step20", { waitUntil: "networkidle" });
    if (res) {
      expect(res.status()).toBe(404);
    }
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/wall is bare/i);
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).not.toMatch(/traceback|sqlalchemy|stack trace|__next_error__/i);
    await expect(page.getByRole("link", { name: /shop backdrops/i })).toBeVisible();
  });

  test("failing API returns friendly error message with no stack trace", async ({ page }) => {
    await page.route("**/api/v1/cart", async (route) => {
      await route.fulfill({
        status: 500,
        contentType: "application/problem+json",
        headers: { "X-Request-ID": "req_pw_500_test" },
        body: JSON.stringify({
          type: "urn:backdrop:error:internal_error",
          title: "Internal Server Error",
          status: 500,
          detail: "Something went wrong on our end. Please try again shortly.",
          code: "internal_error",
          request_id: "req_pw_500_test",
        }),
      });
    });

    await page.goto("/cart", { waitUntil: "networkidle" });
    const alert = page.locator('main [role="alert"]');
    await expect(alert).toBeVisible();
    const text = await alert.innerText();
    expect(text.toLowerCase()).toContain("could not load");
    expect(text).not.toMatch(/traceback|sqlalchemy|node_modules|\.tsx:/i);
  });

  test("API error responses carry RFC 9457 content-type and X-Request-ID", async ({ request }) => {
    const apiBase = process.env.API_PUBLIC_URL ?? "http://localhost:8000";
    const res = await request.get(`${apiBase}/api/v1/products/no-such-backdrop-step20`);
    expect(res.status()).toBe(404);
    expect(res.headers()["content-type"]).toContain("application/problem+json");
    const reqId = res.headers()["x-request-id"];
    expect(reqId).toBeTruthy();
    const body = await res.json();
    expect(body.request_id).toBe(reqId);
    expect(body.code).toBe("not_found");
  });
});
