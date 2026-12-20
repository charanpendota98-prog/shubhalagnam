// A member may only be shown a WhatsApp delivery status when the server actually
// reports one. The interest-send response carries no `whatsapp` field, so any
// member surface that renders "queued / not queued" for the member's own request
// can only ever say "not queued" - a status the server never sent. The same goes
// for an aggregate queue count: it says nothing about the member's own request
// and implies it is in that queue.
//
// Surfaces allowed to show a WhatsApp status are listed with the reason they are
// not member-facing, and the test proves that reason still holds: an endpoint
// that still returns a whatsapp object, or a page still gated by the control
// gate. If either stops being true, this fails instead of quietly allowing it.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

function endpointAfter(route) {
  const at = api.indexOf('"' + route + '"');
  assert.ok(at > 0, route + " not found in backend/main.py");
  const after = api.slice(at);
  const defMatch = /(^|\n)(async )?def [a-z_]+/.exec(after);
  assert.ok(defMatch, "no handler after " + route);
  const defAt = at + defMatch.index;
  const next = api.indexOf("\n@app.", defAt);
  return api.slice(defAt, next > defAt ? next : defAt + 8000);
}

const send = endpointAfter("/api/interest/send");
const reportsWhatsapp = /"whatsapp"\s*:/.test(send);

// Not member-facing. Each entry states why, and test 2 re-proves it.
const OPERATOR_SURFACES = [
  // admin match-send panel: the deliver endpoint reports whatsapp {wanted, queued, failed}
  { file: "src/components/MatchSend.tsx", route: "/api/admin/match-send/deliver" },
  // internal ops dashboard: /growth is gated by requireControlPage() and noindex
  { file: "src/app/(telugu)/growth/growth-client.tsx", gatePage: "src/app/(telugu)/growth/page.tsx" },
];

// The status of the member's own request, or a queue count standing in for it.
const DELIVERY_STATUS = [
  /whatsapp\?\.owner_queued/,
  /whatsapp\?\.queued/,
  /"not queued"/,
  /"queued; delivery is not guaranteed"/,
  /పంపే లిస్ట్‌లో చేరలేదు/,
  /పంపే లిస్ట్‌లో చేరింది/,
  /WhatsApp queue status/,
  /WhatsApp పంపే లిస్ట్/,
  /wa\?\.queued/,
];

export function scanSource(src) {
  return DELIVERY_STATUS.filter((re) => re.test(src)).map(String);
}

function walk(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name === ".next") continue;
      walk(full, out);
    } else if (/\.(tsx|ts)$/.test(entry.name) && !/\.test\./.test(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

const files = [...walk(path.join(root, "src/app")), ...walk(path.join(root, "src/components"))];

test("the detector catches a reintroduced line", () => {
  // Runs every time, so the guard cannot pass by being blind.
  const sample = 'x ? "not queued" : "queued"; {te ? "WhatsApp queue status" : "x"}';
  assert.ok(scanSource(sample).length >= 2, "the detector no longer matches the copy it exists to catch");
  assert.deepEqual(scanSource("no whatsapp status here"), []);
});

test("operator surfaces are still operator-only", () => {
  for (const surface of OPERATOR_SURFACES) {
    if (surface.route) {
      assert.match(
        endpointAfter(surface.route),
        /"whatsapp"\s*:/,
        surface.file + " shows a WhatsApp status, but " + surface.route + " no longer returns a whatsapp field",
      );
    }
    if (surface.gatePage) {
      const page = fs.readFileSync(path.join(root, surface.gatePage), "utf8");
      assert.match(
        page,
        /requireControlPage/,
        surface.file + " shows a WhatsApp queue count, but " + surface.gatePage + " is no longer gated by requireControlPage",
      );
    }
  }
});

test("no member surface renders a WhatsApp delivery status the send response cannot report", () => {
  if (reportsWhatsapp) return; // endpoint now reports it; rewrite the copy before relying on it
  const allowed = new Set(OPERATOR_SURFACES.map((s) => path.join(root, s.file)));
  const offenders = [];
  for (const file of files) {
    if (allowed.has(file)) continue;
    const hits = scanSource(fs.readFileSync(file, "utf8"));
    if (hits.length) offenders.push(path.relative(root, file) + " matches " + hits.join(", "));
  }
  assert.deepEqual(
    offenders,
    [],
    "the interest-send response carries no whatsapp field, so these lines can only report a status the server never sent:\n" +
      offenders.join("\n"),
  );
});
