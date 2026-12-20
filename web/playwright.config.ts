import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000";
const useChromeChannel = process.env.PW_USE_CHROME === "1";
const chromeChannel = useChromeChannel ? { channel: "chrome" as const } : {};
const customChromeExecutable = process.env.PW_CHROME_EXECUTABLE
  ? { launchOptions: { executablePath: process.env.PW_CHROME_EXECUTABLE } }
  : {};

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  timeout: 45_000,
  expect: {
    timeout: 10_000,
    toHaveScreenshot: {
      maxDiffPixelRatio: 0.02,
      animations: "disabled",
    },
  },
  snapshotPathTemplate: "{testDir}/__baselines__/{projectName}/{arg}{ext}",
  use: {
    baseURL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    ...customChromeExecutable,
  },
  projects: [
    // Primary desktop default (existing CI & crawl suites)
    {
      name: "desktop-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1360, height: 900 },
        ...chromeChannel,
      },
    },
    // Full PROMPT.md 1.18 responsive & browser matrix
    {
      name: "galaxy-fold-chromium",
      use: {
        ...devices["Pixel 5"],
        viewport: { width: 280, height: 653 },
        hasTouch: true,
        isMobile: true,
        ...chromeChannel,
      },
    },
    {
      name: "iphone-se-webkit",
      use: { ...devices["iPhone SE"] },
    },
    {
      name: "iphone-14-webkit",
      use: { ...devices["iPhone 14"] },
    },
    {
      name: "iphone-14-landscape-webkit",
      use: {
        ...devices["iPhone 14 landscape"],
      },
    },
    {
      name: "pixel-7-chromium",
      use: { ...devices["Pixel 7"], ...chromeChannel },
    },
    {
      name: "ipad-portrait-webkit",
      use: { ...devices["iPad (gen 7)"] },
    },
    {
      name: "ipad-landscape-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1024, height: 768 },
        hasTouch: true,
        ...chromeChannel,
      },
    },
    {
      name: "laptop-firefox",
      use: {
        ...devices["Desktop Firefox"],
        viewport: { width: 1366, height: 768 },
      },
    },
    {
      name: "desktop-1920-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1920, height: 1080 },
        ...chromeChannel,
      },
    },
    {
      name: "ultrawide-2560-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 2560, height: 1080 },
        ...chromeChannel,
      },
    },
  ],
});
