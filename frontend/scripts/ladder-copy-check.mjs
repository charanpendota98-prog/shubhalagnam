/* Rendered proof for the ladder-copy branch: no visitor-facing page may offer
   the ladder as something a visitor can buy. Paid checkout is closed, so a plan
   price in copy is an offer the site cannot honour.

   Stub API only: no backend, no gateway, no money. Plans come from the live
   /api/plans payload saved on 2026-12-15, never the synthetic fixture. */
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import http from 'node:http';
import fs from 'node:fs';

fs.mkdirSync('artifacts', { recursive: true });
const live = JSON.parse(fs.readFileSync(new URL('./fixtures/pricing-live-2026-12-15.json', import.meta.url)));
const spotlight = { success: true, tiers: { SPOT_3: { price: 149, days: 3 }, SPOT_7: { price: 199, days: 7 }, SPOT_30: { price: 499, days: 30 } } };
const api = http.createServer((req, res) => {
  res.setHeader('Content-Type', 'application/json');
  let data = { success: true, items: [] };
  if (req.url === '/api/plans') data = live;
  if (req.url === '/api/spotlight/rates') data = spotlight;
  if (req.url === '/api/pay/config') data = { success: true, mode: 'unconfigured' };
  if (req.url === '/api/pay/membership/config') { res.statusCode = 404; res.end(JSON.stringify({ success: false, detail: 'Not Found' })); return; }
  if (req.url === '/api/offers/active') data = { success: true, offers: [] };
  if (req.url?.startsWith('/api/cms/banners')) data = { success: true, banners: [] };
  res.end(JSON.stringify(data));
});
await new Promise((r) => api.listen(3191, '127.0.0.1', r));
const log = fs.openSync('artifacts/ladder-copy-server.log', 'w');
const server = spawn('node', ['node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1', '--port', '3108'],
  { env: { ...process.env, BACKEND_URL: 'http://127.0.0.1:3191' }, stdio: ['ignore', log, log] });
const browser = await chromium.launch({ args: ['--no-sandbox'] });
const shots = [];
const rows = [];
const RUN_START = Date.now();

// page key -> { path, must show (per language), what it proves }
const PAGES = [
  { key: 'register', path: '/register',
    shows: { en: ['the first 3 interest requests are free'], te: ['నమోదు ఉచితం'] },
    proves: 'registration nudge offers the free start, not a ₹99 plan' },
  { key: 'channels', path: '/channels',
    shows: { en: ['First 3 interest requests free'], te: ['మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం'] },
    proves: 'channel cards footer drops the ladder price' },
  { key: 'second-marriage', path: '/second-marriage',
    shows: { en: ['where the checkout is not open yet'], te: ['చెల్లింపు ఇంకా తెరవలేదు'] },
    proves: 'FAQ describes paid plans as reference pricing, not an offer' },
];

try {
  for (let i = 0; i < 80; i++) {
    try { if ((await fetch('http://127.0.0.1:3108/status')).ok) break; } catch {}
    await new Promise((r) => setTimeout(r, 300));
  }
  for (const lang of ['en', 'te']) {
    for (const spec of PAGES) {
      for (const width of (spec.key === 'register' ? [390, 1280] : [1280])) {
        const tag = `${spec.key}/${lang}/${width}`;
        const ctx = await browser.newContext({ viewport: { width, height: 1000 } });
        await ctx.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
        const page = await ctx.newPage();
        const url = 'http://127.0.0.1:3108' + (lang === 'en' ? '/en' : '') + spec.path;
        const response = await page.goto(url, { waitUntil: 'load' });
        assert.ok(response && response.status() < 400, `${spec.key} did not load at ${tag}: ${response && response.status()}`);
        await page.waitForTimeout(400);
        const html = await page.content();
        const text = await page.locator('body').innerText();
        for (const phrase of spec.shows[lang]) {
          assert.ok(html.includes(phrase), `${spec.key} is missing its new copy at ${tag}: "${phrase}"`);
        }
        // No ladder price may be offered anywhere in the rendered text.
        assert.equal(/₹\s?99\b/.test(text), false, `${spec.key} still shows ₹99 at ${tag}`);
        if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) throw new Error(`overflow at ${tag}`);
        const shotPath = `artifacts/ladder-${spec.key}-${lang}-${width}.png`;
        await page.screenshot({ path: shotPath, fullPage: true });
        assert.ok(fs.statSync(shotPath).mtimeMs >= RUN_START, `screenshot ${shotPath} was not refreshed by this run`);
        const sha = createHash('sha256').update(fs.readFileSync(shotPath)).digest('hex').slice(0, 8);
        shots.push({ file: shotPath, sha });
        rows.push({ page: spec.key, lang, width, proves: spec.proves, shot: shotPath, sha });
        await ctx.close();
      }
    }
  }
  const hashes = shots.map((s) => s.sha);
  assert.equal(new Set(hashes).size, hashes.length, `duplicate screenshot bytes: ${JSON.stringify(shots)}`);
  console.log(JSON.stringify({ shots, rows }, null, 2));
  fs.writeFileSync('artifacts/ladder-copy-results.json', JSON.stringify({ shots, rows }, null, 2));
} finally {
  await browser.close();
  server.kill();
  api.close();
}
