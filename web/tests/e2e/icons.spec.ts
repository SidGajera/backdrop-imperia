import { expect, test } from "@playwright/test";

const ROUTES = [
  { path: "/", expectedStatus: 200 },
  { path: "/shop", expectedStatus: 200 },
  { path: "/product/jungle-safari", expectedStatus: 200 },
  { path: "/cart", expectedStatus: 200 },
  { path: "/studios", expectedStatus: 200 },
  { path: "/about", expectedStatus: 200 },
  { path: "/contact", expectedStatus: 200 },
  { path: "/not-found-icons-check", expectedStatus: 404 },
];

const VIEWPORTS = [
  { name: "mobile-390", width: 390, height: 844 },
  { name: "desktop-1360", width: 1360, height: 900 },
];

test.describe("Crafted SVG icon system", () => {
  for (const vp of VIEWPORTS) {
    test.describe(vp.name, () => {
      test.use({ viewport: { width: vp.width, height: vp.height } });

      for (const route of ROUTES) {
        test(`${vp.name} ${route.path} renders crafted 48px duotone icons cleanly`, async ({
          page,
        }) => {
          const response = await page.goto(route.path, { waitUntil: "networkidle" });
          if (response) {
            expect(response.status()).toBe(route.expectedStatus);
          }

          const iconStats = await page.evaluate(() => {
            const svgs = [...document.querySelectorAll('svg[viewBox="0 0 48 48"]')];
            const visible = svgs.filter((el) => {
              const r = el.getBoundingClientRect();
              return r.width > 0 && r.height > 0;
            });
            const fixedColors = visible.filter((el) => {
              const html = el.innerHTML;
              return /#[0-9a-fA-F]{3,8}\b/.test(html) || /\brgb\s*\(/i.test(html);
            }).length;
            return {
              total: svgs.length,
              visible: visible.length,
              fixedColors,
            };
          });

          // /shop only shows empty-results icon when filtered to zero results;
          // check empty-results explicitly when filtering below.
          if (route.path !== "/shop") {
            expect(
              iconStats.visible,
              `Expected visible crafted icons on ${route.path} (${vp.name})`,
            ).toBeGreaterThan(0);
          }
          expect(iconStats.fixedColors).toBe(0);
        });
      }
    });
  }

  test("shop zero-result empty state displays empty-results icon", async ({ page }) => {
    await page.goto("/shop?q=xyzzynonexistent999", { waitUntil: "networkidle" });
    const count = await page.locator('svg[viewBox="0 0 48 48"]').count();
    expect(count).toBeGreaterThan(0);
  });
});
