const { chromium } = require("../browser-test/node_modules/playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");

async function main() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    page.setDefaultTimeout(60000);
    await fs.mkdir("production-evidence", { recursive: true });
    await page.goto("https://botmodernize-ai-rishavraj.netlify.app/");
    const button = (name) => page.getByRole("button", { name, exact: typeof name === "string" });
    const wait = (text) => page.getByText(text, {exact: false}).first().waitFor();
    await button("Try Live Demo").click();
    await button("Assess synthetic workbook").click();
    await page.getByRole("heading", {name: "Translated Python"}).waitFor();
    await page.screenshot({ path: "production-evidence/assessment.png", fullPage: true });
    await button("Review validation").click();
    await page.getByLabel("Inject a validation fault").check();
    await button("Run validation").click();
    await wait("Review Required");
    assert.equal(await button("Review approval").count(), 0);
    await page.screenshot({ path: "production-evidence/mismatch.png", fullPage: true });
    await page.getByLabel("Inject a validation fault").uncheck();
    await button("Run validation").click();
    await button("Review approval").click();
    await button("Approve migration").click();
    await button("Execute migration").click();
    await wait("Executed");
    const [download] = await Promise.all([page.waitForEvent("download"), button("Download approved package").click()]);
    assert.match(download.suggestedFilename(), /\.zip$/);
    await download.saveAs("production-evidence/migration.zip");
    await page.screenshot({ path: "production-evidence/execution.png", fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    await page.screenshot({ path: "production-evidence/mobile.png", fullPage: true });
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
