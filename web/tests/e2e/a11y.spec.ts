import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES_TO_CHECK = [
  "/",
  "/shop",
  "/shop?collection=birthday",
  "/product/jungle-safari",
  "/cart",
  "/checkout",
  "/studios",
  "/custom",
  "/about",
  "/contact",
  "/faq",
  "/policies",
  "/not-found-check-404",
  "/admin/login",
];

const VIEWPORTS = [
  { name: "mobile-390", width: 390, height: 844 },
  { name: "desktop-1360", width: 1360, height: 900 },
];

const recordedResults: Array<{
  viewport: string;
  route: string;
  status: number | null;
  blockingCount: number;
  violations: Array<{
    id: string;
    impact: string | null;
    description: string;
    nodes: Array<{ target: string[]; summary: string | undefined }>;
  }>;
}> = [];

test.describe("Accessibility (axe WCAG 2.2 AA)", () => {
  test.afterAll(() => {
    const reportPath = process.env.AXE_REPORT_PATH;
    if (!reportPath) return;
    fs.mkdirSync(path.dirname(reportPath), { recursive: true });
    fs.writeFileSync(reportPath, JSON.stringify(recordedResults, null, 2), "utf8");
  });

  for (const vp of VIEWPORTS) {
    test.describe(vp.name, () => {
      test.use({ viewport: { width: vp.width, height: vp.height } });

      for (const route of PAGES_TO_CHECK) {
        test(`${vp.name} ${route} has no serious or critical axe violations`, async ({ page }) => {
          const response = await page.goto(route, { waitUntil: "load" });
          const expectedStatus = route === "/not-found-check-404" ? 404 : 200;
          if (response) {
            expect(response.status(), `Unexpected status for ${route}`).toBe(expectedStatus);
          }
          await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

          // Dismiss consent banner cleanly if visible so underlying controls remain unobstructed.
          const declineBtn = page.getByRole("button", { name: "Decline" });
          await declineBtn.waitFor({ state: "visible", timeout: 2500 }).catch(() => {});
          if (await declineBtn.isVisible().catch(() => false)) {
            await declineBtn.click();
          }

          const results = await new AxeBuilder({ page })
            .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
            .analyze();

          const blocking = results.violations.filter(
            (v) => v.impact === "serious" || v.impact === "critical",
          );

          const mapped = blocking.map((v) => ({
            id: v.id,
            impact: v.impact ?? null,
            description: v.description,
            nodes: v.nodes.map((n) => ({
              target: n.target.map((t) => String(t)),
              summary: n.failureSummary,
            })),
          }));

          recordedResults.push({
            viewport: vp.name,
            route,
            status: response?.status() ?? null,
            blockingCount: mapped.length,
            violations: mapped,
          });

          if (mapped.length > 0) {
            console.log(
              `AXE VIOLATIONS [${vp.name}] ${route}:`,
              JSON.stringify(mapped, null, 2),
            );
          }

          expect(blocking, `Found serious/critical a11y issues on ${route} (${vp.name})`).toEqual(
            [],
          );
        });
      }
    });
  }
});
