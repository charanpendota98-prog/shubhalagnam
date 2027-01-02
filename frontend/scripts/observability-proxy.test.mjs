import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const config = fs.readFileSync(new URL("../next.config.mjs", import.meta.url), "utf8");
const origin = fs.readFileSync(new URL("../src/lib/backend-origin.mjs", import.meta.url), "utf8");
const proxy = fs.readFileSync(new URL("../src/proxy.ts", import.meta.url), "utf8");

test("metrics are proxied to the backend without publishing port 8000", () => {
  // The proxy moved out of next.config.mjs: a rewrite destination is fixed at build time and
  // shipped the CI runner's own backend port. /metrics is still proxied, now by src/proxy.ts
  // against an origin read from the serving process (src/lib/backend-origin.mjs).
  assert.doesNotMatch(config, /source:\s*['"]\/metrics['"]/, "the build-time /metrics rewrite is back");
  assert.match(origin, /BACKEND_PROXIED_EXACT_PATHS\s*=\s*\[[^\]]*"\/metrics"/, "/metrics is no longer in the proxied path list");
  assert.match(proxy, /NextResponse\.rewrite\(/, "the proxy no longer rewrites the proxied paths");
});

test("metrics stay behind the backend operator token gate", () => {
  const observability = fs.readFileSync(new URL("../../backend/observability.py", import.meta.url), "utf8");
  assert.match(observability, /METRICS_TOKEN/);
  assert.match(observability, /hmac\.compare_digest/);
  assert.match(observability, /never profile IDs/i);
  assert.match(observability, /request bodies/i);
});
