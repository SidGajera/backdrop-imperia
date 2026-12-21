import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";
const customChromeExecutable = process.env.PW_CHROME_EXECUTABLE
  ? { launchOptions: { executablePath: process.env.PW_CHROME_EXECUTABLE } }
  : {};

export default defineConfig({
  testDir: "../tests/smoke",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: {
    baseURL,
    viewport: { width: 1360, height: 900 },
    screenshot: "only-on-failure",
    ...customChromeExecutable,
  },
  projects: [
    {
      name: "smoke-chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1360, height: 900 } },
    },
  ],
});
