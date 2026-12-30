// Pictures of the add-on for the listing. Run after tests/in_splunk.py.
import { mkdirSync } from "node:fs";
import { chromium } from "playwright";

mkdirSync("out", { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const base = "http://localhost:8000/en-US";
const shot = async (name, url, wait = 9000) => {
	if (url) await page.goto(base + url, { waitUntil: "load" });
	await page.waitForTimeout(wait);
	await page.screenshot({ path: `out/${name}.png` });
};
await page.goto(`${base}/account/login`);
await page.fill("input[name=username]", "admin");
await page.fill("input[name=password]", "Test-pass-1");
await page.press("input[name=password]", "Enter");
await shot("home", undefined, 8000);
await shot("configuration", "/app/TA_automatio/configuration");
await shot("tasks", "/app/TA_automatio/tasks");
await shot("alert", "/app/TA_automatio/alert?s=%2FservicesNS%2Fnobody%2FTA_automatio%2Fsaved%2Fsearches%2FDisk%2520full");
await page.getByText("Edit", { exact: true }).first().click().catch((error) => console.log(error.message.slice(0, 300)));
await shot("alert-menu", undefined, 1500);
await page.getByText("Edit Alert").first().click().catch((error) => console.log(error.message.slice(0, 300)));
await shot("alert-edit", undefined, 5000);
console.log((await page.locator("body").innerText()).slice(0, 1500));
await browser.close();
