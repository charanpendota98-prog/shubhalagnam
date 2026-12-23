/**
 * The redirect watch must fail on every way a rename can half-land.
 *
 * The guard runs in the nightly against production, so the merge gate never sees it work.
 * This is what proves it bites: a stub site that serves each broken shape - the old
 * address answering 200, a redirect to the wrong place, a canonical still at the old
 * slug, a sitemap still listing it - plus the one shape that must pass. Without this the
 * nightly would be the first thing ever to run it, on the night it matters.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const GUARD = path.join(ROOT, "..", "scripts", "caste-slug-redirects-served.mjs");
const FROM = "yadava_goud";
const TO = "yadava_golla";
const SITE = "https://manavivaha.in";

/* MODE decides which part of the rename the stub gets wrong. "good" gets nothing wrong. */
function startStub(mode) {
  return new Promise((resolve) => {
    const server = http.createServer((request, response) => {
      const pathname = new URL(request.url, "http://stub").pathname;
      if (pathname === "/robots.txt") {
        response.writeHead(200, { "content-type": "text/plain" }).end("User-Agent: *\nAllow: /\n");
        return;
      }
      if (pathname === "/sitemap.xml") {
        const listed = mode === "sitemap-old" ? FROM : TO;
        response
          .writeHead(200, { "content-type": "application/xml" })
          .end(`<?xml version="1.0"?><urlset><url><loc>${SITE}/castes/${listed}-bride</loc></url></urlset>`);
        return;
      }
      const renamed = pathname.includes(TO);
      if (pathname.includes(FROM)) {
        if (mode === "no-redirect") {
          response.writeHead(200, { "content-type": "text/html" }).end("<html></html>");
          return;
        }
        const target = pathname.replace(FROM, mode === "wrong-target" ? "some_other_community" : TO);
        response.writeHead(301, { location: target }).end();
        return;
      }
      if (renamed) {
        const canonical = mode === "canonical-old" ? pathname.replace(TO, FROM) : pathname;
        /* A noindex on the new address is the community gate, not a broken move: the
           guard must print it and pass, or it would red the nightly for a decision
           someone made on purpose. */
        const robots = mode === "noindex-new" ? '<meta name="robots" content="noindex, follow">' : "";
        response
          .writeHead(200, { "content-type": "text/html" })
          .end(`<!doctype html><html><head>${robots}<link rel="canonical" href="${SITE}${canonical}"></head><body>ok</body></html>`);
        return;
      }
      response.writeHead(404, { "content-type": "text/plain" }).end("not found");
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, base: `http://127.0.0.1:${server.address().port}` }));
  });
}

function slugMap(body) {
  const dir = mkdtempSync(path.join(os.tmpdir(), "slugmap-"));
  const file = path.join(dir, "public-slugs.mjs");
  writeFileSync(file, body);
  return file;
}

function runGuard(base, mapPath) {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [GUARD], {
      env: { ...process.env, BASE_URL: base, SLUG_MAP_PATH: mapPath },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let out = "";
    child.stdout.on("data", (chunk) => (out += chunk.toString()));
    child.stderr.on("data", (chunk) => (out += chunk.toString()));
    child.on("close", (code) => resolve({ code, out }));
  });
}

async function judge(mode, mapBody) {
  const { server, base } = await startStub(mode);
  const map = slugMap(
    mapBody ??
      `export function renamedSlugs(){return [{key:"${FROM}",from:"${FROM}",to:"${TO}"}]}\n`,
  );
  try {
    return await runGuard(base, map);
  } finally {
    server.close();
  }
}

test("a rename that redirects, publishes and claims itself passes", async () => {
  const { code, out } = await judge("good");
  assert.equal(code, 0, out);
  assert.match(out, /every renamed address redirects permanently/);
});

test("an old address answering 200 fails", async () => {
  const { code, out } = await judge("no-redirect");
  assert.equal(code, 1, out);
  assert.match(out, /expected a permanent redirect to \/castes\/yadava_golla-bride/);
});

test("a redirect to the wrong community fails", async () => {
  const { code, out } = await judge("wrong-target");
  assert.equal(code, 1, out);
  assert.match(out, /some_other_community/);
});

test("a canonical still at the old slug fails", async () => {
  const { code, out } = await judge("canonical-old");
  assert.equal(code, 1, out);
  assert.match(out, /expected a canonical at \/castes\/yadava_golla-bride/);
});

test("a sitemap still listing the old slug fails", async () => {
  const { code, out } = await judge("sitemap-old");
  assert.equal(code, 1, out);
  assert.match(out, /the sitemap does not list \/castes\/yadava_goud-bride/);
});

test("a noindex on the new address is printed and does not fail the run", async () => {
  const { code, out } = await judge("noindex-new");
  assert.equal(code, 0, out);
  assert.match(out, /note \/castes\/yadava_golla-bride carries "noindex, follow"/);
});

test("an empty rename map fails rather than passing by checking nothing", async () => {
  const { code, out } = await judge("good", "export function renamedSlugs(){return []}\n");
  assert.equal(code, 1, out);
  assert.match(out, /would pass by checking nothing/);
});
