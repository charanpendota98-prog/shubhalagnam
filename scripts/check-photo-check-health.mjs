#!/usr/bin/env node
/**
 * The live site must be able to run its photo face check.
 *
 * WHY THIS EXISTS
 * Registration runs a face check on the uploaded photo. If opencv cannot be imported,
 * or the ONNX model is missing or the wrong version, every registration returns 503
 * {"reason":"FACE_CHECK_UNAVAILABLE"} - and the message tells the member to try again
 * later, which is right for them and is also why nobody escalates: it reads as
 * transient. Meanwhile the site serves every page and /api/health answers "ok".
 * Measured 2026-12-22 by moving the model file away: the app booted, pages served, and
 * nothing anywhere said no new member could join.
 *
 * WHAT IT CHECKS
 * GET <base>/api/health and require photo_check === "ok". A missing field is a failure,
 * not a pass: an older build that does not report the field cannot prove the check runs,
 * and "not reported" must never read as "fine".
 *
 * Usage: node scripts/check-photo-check-health.mjs [base-url]
 * Exit 0 when the field is "ok", 1 otherwise. The nightly job turns that into the alert.
 */
const base = (process.argv[2] || "https://manavivaha.in").replace(/\/$/, "");

const res = await fetch(`${base}/api/health`).catch((err) => {
  console.error(`photo-check health: could not reach ${base}/api/health: ${err.message}`);
  process.exit(1);
});
const body = await res.text();
let payload = null;
try {
  payload = JSON.parse(body);
} catch {
  console.error(`photo-check health: ${base}/api/health did not answer JSON (status ${res.status})`);
  process.exit(1);
}
const value = payload.photo_check;
if (value === "ok") {
  console.log(`photo-check health: ok (${base}/api/health status ${res.status})`);
  process.exit(0);
}
if (value === undefined) {
  console.error(
    `photo-check health: ${base}/api/health does not report photo_check at all. ` +
      `That is a failure, not a pass: an unreported field cannot prove the face check runs.`,
  );
  process.exit(1);
}
console.error(
  `photo-check health: the site reports photo_check=${JSON.stringify(value)}. ` +
    `Registrations will fail with 503 FACE_CHECK_UNAVAILABLE until it is fixed.`,
);
process.exit(1);
