// Pictures of the add-on for the listing. Run after tests/in_splunk.py.
import { mkdirSync } from "node:fs";
import { chromium } from "playwright";

mkdirSync("out", { recursive: true });

// Example rows instead of the ones the tests left behind.
process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0";
const rest = (method, path, body) =>
	fetch(`https://localhost:8089${path}`, {
		method,
		headers: { Authorization: `Basic ${Buffer.from("admin:Test-pass-1").toString("base64")}` },
		body: body && new URLSearchParams(body),
	}).then(async (r) => console.log(method, path, r.status, r.ok ? "" : (await r.text()).slice(0, 300)));
const rows = [
	["Certificate runs out", "The certificate of shop.example.com expires in 9 days. Find out who issues it and list the steps to renew it.", "Issued by Let's Encrypt. 1. Run certbot renew on the web server. 2. Reload nginx. 3. Open the site and check the new date.", 21, 95],
	["New error in the logs", "web-3 reports the error \"upstream prematurely closed connection\". Search the web for the cause and describe the fix in five lines.", "The application closed the connection before it had answered, most often because a worker ran out of time. Raise the worker timeout, then look for the slow request in the application log.", 34, 140],
];
await rest("DELETE", "/servicesNS/nobody/TA_automatio/TA_automatio_account/wrong");
await rest("DELETE", "/servicesNS/nobody/TA_automatio/storage/collections/data/automatio_tasks");
await rest("POST", "/servicesNS/nobody/TA_automatio/search/jobs", {
	exec_mode: "oneshot",
	search: `| makeresults count=${rows.length} | streamstats count as n | eval ${["alert", "task", "answer", "credits_spent", "seconds"]
		.map((field, i) => `${field}=case(${rows.map((row, n) => `n=${n + 1},${JSON.stringify(row[i])}`).join(",")})`)
		.join(", ")} | eval started=now()-3600*n, ended=started+seconds, status="completed", note="", link="https://automatio.ai/chat/example-".n | fields - _time n seconds | outputlookup automatio_tasks`,
});

const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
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
const click = (locator) => locator.first().click({ timeout: 15000 }).catch((error) => console.log(error.message.slice(0, 200)));
await shot("search", "/app/TA_automatio/search?q=search%20index%3Dweb%20status%3D500&earliest=-15m&latest=now", 12000);
await click(page.getByText("Got it!"));
await click(page.getByText("Save As", { exact: true }));
// A hint about another product of Splunk can cover the right half of the menu.
await page.getByText("Alert", { exact: true }).first().click({ position: { x: 12, y: 12 }, timeout: 15000 }).catch((error) => console.log(error.message.slice(0, 200)));
await shot("save-as-alert", undefined, 3000);
await click(page.getByText("Add Actions"));
await shot("add-actions", undefined, 2000);
await click(page.getByText("Automatio: hand a task"));
await page.waitForTimeout(3000);
await page.locator("[name='action.automatio_task.param.task']").first()
	.fill('$result.host$ reports the error "$result.message$". Search the web for the cause and describe the fix in five lines.', { timeout: 5000 })
	.catch((error) => console.log(error.message.slice(0, 200)));
await shot("alert-action", undefined, 2000);
await browser.close();
