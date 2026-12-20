import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES_TO_CHECK = [
  "/",
  "/shop",
  "/product/jungle-safari",
  "/cart",
  "/studios",
  "/custom",
  "/about",
  "/contact",
  "/faq",
  "/policies",
  "/admin/login",
];

test.describe("Accessibility (axe WCAG 2.2 AA)", () => {
  for (const route of PAGES_TO_CHECK) {
    test(`${route} has no serious or critical axe violations`, async ({ page }) => {
      await page.goto(route, { waitUntil: "load" });
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      // Dismiss consent banner cleanly if visible so underlying controls remain unobstructed.
      const declineBtn = page.getByRole("button", { name: "Decline" });
      await declineBtn.waitFor({ state: "visible", timeout: 5000 }).catch(() => {});
      if (await declineBtn.isVisible().catch(() => false)) {
        await declineBtn.click();
      }

      const results = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
        .analyze();

      const blocking = results.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      );

      if (blocking.length > 0) {
        console.log(
          `AXE VIOLATIONS on ${route}:`,
          JSON.stringify(
            blocking.map((v) => ({
              id: v.id,
              impact: v.impact,
              description: v.description,
              nodes: v.nodes.map((n) => ({
                target: n.target,
                summary: n.failureSummary,
              })),
            })),
            null,
            2,
          ),
        );
      }

      expect(blocking, `Found serious/critical a11y issues on ${route}`).toEqual([]);
    });
  }
});
