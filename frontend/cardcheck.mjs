import { chromium } from "@playwright/test";
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1280, height: 1000 } });
for (const [path, name, marker] of [["/pricing","te","సంబంధం"],["/en/pricing","en","Sambandham"]]) {
  await p.goto("http://127.0.0.1:3016" + path, { waitUntil: "domcontentloaded" });
  await p.waitForTimeout(4500);
  const t = await p.evaluate(() => document.body.innerText);
  const lines = t.split("\n").map(s=>s.trim()).filter(Boolean);
  const i = lines.findIndex(l => l.includes(marker));
  console.log("=== " + path + " markerLine=" + i + " totalLines=" + lines.length);
  console.log(lines.slice(Math.max(0,i-6), i+22).map((l,n)=> "  " + l.slice(0,120)).join("\n"));
  await p.screenshot({ path: `/tmp/shots2/pricing-${name}.png`, fullPage: true });
}
await b.close();
