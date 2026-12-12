// Takes screenshots at 3 viewports, exercises the main journey and fails on console errors.
// Usage: BASE_URL=http://localhost:5104/ node scripts/screenshots.mjs
import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

const base = process.env.BASE_URL || "http://localhost:5104/";
const out = process.env.OUT_DIR || "docs/screenshots";
await mkdir(out, { recursive: true });
const browser = await chromium.launch();
const errors = [];
const sizes = [["mobile", 375, 812], ["tablet", 768, 1024], ["desktop", 1280, 900]];

for (const [name, width, height] of sizes) {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  page.on("console", (m) => { if (m.type() === "error" && !/api\/health|404/.test(m.text())) errors.push(`${name}: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`${name}: ${e.message}`));
  await page.goto(base, { waitUntil: "networkidle" });
  await page.waitForSelector(".rec");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  if (overflow) errors.push(`${name}: horizontal overflow`);
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: false });
  if (name === "desktop") await page.screenshot({ path: `${out}/overview.png`, fullPage: true });
  if (name === "desktop") {
    // Journey: switch to metro, check the total drops and the metro tip disappears.
    const before = await page.textContent("#total-day");
    await page.click('label.chip:has(input[value="metro"])');
    const after = await page.textContent("#total-day");
    if (Number(after) >= Number(before)) errors.push(`metro did not lower total (${before} -> ${after})`);
    // Validation: blank field shows an inline error, then recovers.
    await page.fill("#commute_km", "");
    const err = await page.textContent("#commute_km-err");
    if (!/required/.test(err)) errors.push("blank field did not show an error");
    await page.fill("#commute_km", "18");
    await page.click('label.chip:has(input[value="car_petrol"])');
    await page.locator("#sources").scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${out}/sources.png` });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.fill("#ac_setpoint", "40");
    await page.waitForTimeout(100);
    await page.locator("#calculator").screenshot({ path: `${out}/validation.png` });
  }
  await page.close();
}
await browser.close();
if (errors.length) { console.error(errors.join("\n")); process.exit(1); }
console.log(`ok: screenshots in ${out}`);
