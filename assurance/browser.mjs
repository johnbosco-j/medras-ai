import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const origin = process.argv[2];
const output = process.argv[3];
if (!origin || !output) {
  console.error("FAIL usage: browser.mjs <origin> <output>");
  process.exit(1);
}

const screenshotDir = path.join(output, "screenshots");
fs.mkdirSync(screenshotDir, { recursive: true });

let browser;
try {
  browser = await chromium.launch({ headless: true });
} catch (error) {
  console.error(`BLOCKED Playwright browser is unavailable: ${error.message.split("\n")[0]}`);
  process.exit(2);
}

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const pageErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("response", (response) => {
    if (response.url().includes("/api/proxy/") && response.status() >= 400) {
      pageErrors.push(`API ${response.status()} ${new URL(response.url()).pathname}`);
    }
  });
  await page.addInitScript(() => {
    localStorage.setItem("medras_pinned_passport_v1:synthetic", '{"synthetic":true}');
    localStorage.setItem("medras_offline_action_queue_v1", '[{"synthetic":true}]');
  });
  await page.goto(`${origin}/app`, { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.getByRole("heading", { name: /ask your health records/i }).waitFor({ timeout: 30000 });
  await page.getByText(/Active Profile:/).waitFor({ timeout: 10000 });

  if (
    (await page.evaluate(() => localStorage.getItem("medras_pinned_passport_v1:synthetic"))) !== null
    || (await page.evaluate(() => localStorage.getItem("medras_offline_action_queue_v1"))) !== null
  ) {
    throw new Error("Legacy persistent medical cache was not purged");
  }
  await page.screenshot({ path: path.join(screenshotDir, "desktop.png"), fullPage: true });

  await page.getByRole("button", { name: /open voice studio settings/i }).click();
  await page.getByRole("dialog", { name: /medras voice studio/i }).waitFor({ timeout: 5000 });
  await page.screenshot({ path: path.join(screenshotDir, "voice-studio.png"), fullPage: true });
  await page.getByRole("button", { name: /close voice studio/i }).click();

  await page.setViewportSize({ width: 768, height: 1024 });
  await page.screenshot({ path: path.join(screenshotDir, "tablet.png"), fullPage: true });
  await page.setViewportSize({ width: 375, height: 812 });
  await page.locator('nav[aria-label="Mobile navigation"]').waitFor({ state: "visible", timeout: 5000 });
  await page.screenshot({ path: path.join(screenshotDir, "mobile.png"), fullPage: true });

  if (pageErrors.length) throw new Error(`Browser runtime errors: ${pageErrors.length}`);
  console.log("PASS Desktop, tablet, mobile and Voice Studio rendered; legacy sensitive storage purged");
} catch (error) {
  await page.screenshot({ path: path.join(screenshotDir, "failure.png"), fullPage: true }).catch(() => {});
  console.error(`FAIL ${error.message.split("\n")[0]}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
