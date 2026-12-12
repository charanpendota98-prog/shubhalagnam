// Render every public route in the requested locale and dump the visible DOM
// text (plus header text, plus screenshots) for the Latin-word scan.
//   node audit/render.mjs <te|en> <outDir> [route ...]
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const [, , lang = "te", outDir = "/tmp/audit/te", ...routeArgs] = process.argv;
const BASE = process.env.AUDIT_BASE || "http://127.0.0.1:3000";

const ROUTES = routeArgs.length ? routeArgs : [
  "/", "/biodata", "/blog", "/bureau", "/castes", "/channels", "/compare",
  "/districts", "/events", "/lagna-patrika", "/login", "/matches", "/me",
  "/muhurtham", "/offline", "/pelli-choopulu", "/porutham", "/pricing",
  "/privacy", "/referral", "/referral/register", "/refund", "/register",
  "/requests", "/safety", "/saved-searches", "/search", "/second-marriage",
  "/shortlist", "/spotlight", "/status", "/stories", "/terms", "/vendors",
  "/vendors/campaign", "/vendors/kit", "/vendors/register", "/verify",
  "/contact/resolve", "/blog/why-telugu-matrimony-is-different",
  "/castes/reddy", "/review/demo", "/r/demo",
];

fs.mkdirSync(outDir, { recursive: true });

const slug = (route) => (route === "/" ? "home" : route.replace(/^\//, "").replace(/[^a-zA-Z0-9._-]+/g, "_"));

const browser = await chromium.launch();
const results = [];
const context = await browser.newContext({ viewport: { width: 1366, height: 900 }, locale: "te-IN" });
const page = await context.newPage();

for (const route of ROUTES) {
  const url = BASE + (lang === "en" ? "/en" + (route === "/" ? "" : route) : route);
  const entry = { route, url, status: null, error: null };
  try {
    const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 });
    entry.status = response ? response.status() : null;
    await page.waitForTimeout(1200);
    // Open the two header disclosures so their labels are part of the render.
    for (const label of ["Studios", "More"]) {
      const button = page.locator(`header button:has-text("${label}")`).first();
      if (await button.count()) {
        try { await button.click({ timeout: 1500 }); await page.waitForTimeout(250); } catch {}
      }
    }
    const data = await page.evaluate(() => {
      const header = document.querySelector("header");
      const main = document.querySelector("main");
      const navText = Array.from(document.querySelectorAll("header a, header button, header span"))
        .map((el) => (el.textContent || "").replace(/\s+/g, " ").trim())
        .filter(Boolean);
      const hidden = (el) => {
        const style = window.getComputedStyle(el);
        return style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0;
      };
      const bodyText = Array.from(document.querySelectorAll("body *"))
        .filter((el) => el.children.length === 0 && !hidden(el))
        .map((el) => (el.textContent || "").replace(/\s+/g, " ").trim())
        .filter(Boolean);
      return {
        lang: document.documentElement.lang,
        datasetLang: document.documentElement.dataset.lang || "",
        title: document.title,
        headerText: header ? header.innerText : "",
        headerItems: Array.from(new Set(navText)),
        mainText: main ? main.innerText : "",
        bodyText: Array.from(new Set(bodyText)),
        html: document.documentElement.outerHTML,
      };
    });
    Object.assign(entry, data);
    entry.html = undefined;
    fs.writeFileSync(path.join(outDir, slug(route) + ".html"), data.html);
    fs.writeFileSync(path.join(outDir, slug(route) + ".json"), JSON.stringify({ ...entry, html: undefined }, null, 2));
    await page.screenshot({ path: path.join(outDir, slug(route) + ".png"), fullPage: false });
  } catch (error) {
    entry.error = String(error && error.message ? error.message : error);
  }
  results.push(entry);
  console.log(`${String(entry.status || "ERR").padEnd(4)} ${route} ${entry.error ? "(" + entry.error.slice(0, 80) + ")" : ""}`);
}

await context.close();
await browser.close();
fs.writeFileSync(path.join(outDir, "_index.json"), JSON.stringify(results.map(({ route, url, status, error, title, lang }) => ({ route, url, status, error, title, lang })), null, 2));
