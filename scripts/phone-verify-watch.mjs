#!/usr/bin/env node
/**
 * The phone-verification line, read from the box itself.
 *
 * Runs ON the VM, next to the other host scripts, on the same schedule as the
 * nightly. It reads the local admin health endpoint over loopback, takes the
 * `phone_verification` block, and prints one line in the shape the nightly
 * already alerts on.
 *
 * WHY HERE AND NOT IN ACTIONS: the admin key can do a great deal, and a copy of
 * it in a repository secret is readable by every workflow that exists now or
 * later. The key stays on the box; the read is loopback; only the resulting line
 * leaves.
 *
 * A FAILED READ IS NOT GREEN. If the endpoint is unreachable, refuses the key,
 * or answers something that is not the expected payload, the line is `unknown`
 * and the exit code is non-zero. A monitor that goes quiet when the thing it
 * watches breaks is worse than no monitor.
 *
 * Usage:
 *   node scripts/phone-verify-watch.mjs --key-file /path/where/the/key/lives
 *   node scripts/phone-verify-watch.mjs --url http://127.0.0.1:8000/api/admin/health
 *
 * Exit codes: 0 success, 1 fail, 2 unknown (including any read failure).
 */
import fs from "node:fs";
import process from "node:process";

import { phoneVerificationLine } from "./nightly-alert.mjs";

/** What one health response means. Pure, so it can be tested without a box. */
export function decideFromResponse({ status = 0, body = null, error = "" } = {}) {
  if (error) return { line: "unknown", exit: 2, message: `phone-verify=unknown (read failed: ${error})` };
  if (status === 401 || status === 403) {
    return { line: "unknown", exit: 2, message: "phone-verify=unknown (admin health refused the key)" };
  }
  if (status !== 200) {
    return { line: "unknown", exit: 2, message: `phone-verify=unknown (admin health answered ${status})` };
  }
  let payload = body;
  if (typeof body === "string") {
    try {
      payload = JSON.parse(body);
    } catch {
      return { line: "unknown", exit: 2, message: "phone-verify=unknown (admin health did not answer JSON)" };
    }
  }
  const line = phoneVerificationLine(payload);
  const pv = payload && typeof payload === "object" ? payload.phone_verification : null;
  if (line === "unknown") {
    return { line, exit: 2, message: "phone-verify=unknown (payload carried no phone_verification block)" };
  }
  if (line === "fail") {
    const reason = (pv && pv.alert && pv.alert.line) || "members cannot verify a phone";
    return { line, exit: 1, message: `phone-verify=fail (${reason})` };
  }
  const ready = pv && Array.isArray(pv.ready) ? pv.ready.join(",") || "none" : "none";
  const cap = pv && pv.capability ? pv.capability : "unknown";
  return { line, exit: 0, message: `phone-verify=success (capability=${cap}, ready=${ready})` };
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i];
    if (!key.startsWith("--")) throw new Error(`unexpected argument: ${key}`);
    const value = argv[i + 1];
    if (value === undefined || value.startsWith("--")) throw new Error(`--${key.slice(2)} needs a value`);
    out[key.slice(2)] = value;
    i += 1;
  }
  return out;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const url = args.url || process.env.PHONE_VERIFY_HEALTH_URL || "http://127.0.0.1:8000/api/admin/health";
  let key = process.env.TSAP_ADMIN_KEY || "";
  if (!key && args["key-file"]) {
    try {
      key = fs.readFileSync(args["key-file"], "utf8").trim();
    } catch (err) {
      const out = decideFromResponse({ error: `key file unreadable: ${err.code || "error"}` });
      console.log(out.message);
      process.exit(out.exit);
    }
  }
  if (!key) {
    const out = decideFromResponse({ error: "no admin key (set TSAP_ADMIN_KEY or pass --key-file)" });
    console.log(out.message);
    process.exit(out.exit);
  }
  let result;
  try {
    const response = await fetch(url, { headers: { "x-admin-key": key }, signal: AbortSignal.timeout(8000) });
    const text = await response.text();
    result = decideFromResponse({ status: response.status, body: text });
  } catch (err) {
    result = decideFromResponse({ error: (err && err.name) || "unreachable" });
  }
  console.log(result.message);
  process.exit(result.exit);
}

if (process.argv[1] && process.argv[1].endsWith("phone-verify-watch.mjs")) main();
