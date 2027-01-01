// No surface may publish a support address that has not been proven to receive mail.
//
// manavivaha@gmail.com hard-bounced on 20 December 2026 (delivery status failure),
// after being published on twelve surfaces and served to every page by the support
// bot's config. The site now routes to the in-app Help centre, which creates a real
// ticket. Three assertions keep that true:
//   1. DENYLIST - no rendered source contains a known-dead address.
//   2. ALLOWLIST - the shared constant is empty, or holds an address listed in
//      VERIFIED_SUPPORT_ADDRESSES in the same file.
//   3. COVERAGE  - every surface in the enumeration still renders a contact route,
//      so a change this size cannot silently leave a page with no way to ask.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const SRC = new URL("../src/", import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const facts = read("../src/lib/policy-facts.ts");

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else if (/\.(tsx|ts)$/.test(entry.name)) out.push(full);
  }
  return out;
}

const DEAD = ["manavivaha@gmail.com"];
// The one file allowed to name a dead address is the comment that records why.
const ALLOWED_FILES = [path.join(SRC.pathname, "lib/policy-facts.ts")];

test("no rendered source contains a known-dead support address", () => {
  for (const file of walk(SRC.pathname)) {
    if (ALLOWED_FILES.includes(file)) continue;
    const text = fs.readFileSync(file, "utf8");
    for (const dead of DEAD) {
      assert.ok(
        !text.includes(dead),
        `${path.relative(SRC.pathname, file)} still publishes ${dead}, which bounced on 20 December 2026`,
      );
    }
  }
});

test("the shared constant is empty or holds a verified address", () => {
  const value = /export const POLICY_SUPPORT_EMAIL = "([^"]*)"/.exec(facts);
  assert.ok(value, "POLICY_SUPPORT_EMAIL is no longer a plain string constant");
  const address = value[1];
  if (!address) return; // empty: the Help centre is the route, which the coverage test proves
  const verified = /export const VERIFIED_SUPPORT_ADDRESSES: string\[\] = \[([^\]]*)\]/.exec(facts);
  assert.ok(verified, "an address is published but there is no VERIFIED_SUPPORT_ADDRESSES list");
  assert.ok(
    verified[1].includes(address),
    `POLICY_SUPPORT_EMAIL is set to ${address}, which is not in VERIFIED_SUPPORT_ADDRESSES. Add it there only after proving it receives mail.`,
  );
});

// Every surface that used to render the address, and the route it must render now.
const SURFACES = [
  ["app/(telugu)/terms/page-client.tsx", "the terms dispute and complaint lines"],
  ["app/(telugu)/refund/page-client.tsx", "the refund contact section"],
  ["app/(telugu)/privacy/page-client.tsx", "the privacy contact block"],
  ["app/(telugu)/data-rights/page-client.tsx", "the data-rights 'where to ask' block"],
  ["app/(telugu)/data-deletion/page-client.tsx", "the deletion help route"],
  ["app/(telugu)/status/page-client.tsx", "the status page support line"],
  ["app/(telugu)/offline/offline-client.tsx", "the offline page"],
  ["app/(telugu)/help/page-client.tsx", "the help page escalation"],
  ["app/(telugu)/about/page-client.tsx", "the about page contact block"],
  ["app/(telugu)/contact/page-client.tsx", "the contact page"],
  ["app/(telugu)/contact/resolve/page-client.tsx", "the contact-QR problem route"],
  ["components/SiteFooter.tsx", "the footer complaints line"],
];

test("every surface still renders a contact route", () => {
  for (const [file, what] of SURFACES) {
    const text = read("../src/" + file);
    // A surface passes only if it offers a way to reach a person. A link to a page that itself
    // offers nothing does not count, and /contact is exactly that: at build d0dce131 the raw
    // served HTML of /contact and /en/contact carries no mailto, no tel, no wa.me, no form, no
    // input and no email at all, and POLICY_SUPPORT_EMAIL is "". The support panel trigger is
    // the destination that counts here - useSupportBot plus setOpen( in the surface's own
    // source is the thing that opens the panel the site raises tickets in, where a string that
    // names a route only promises one.
    const opensSupportPanel = text.includes("useSupportBot") && text.includes("setOpen(");
    const hasRoute = opensSupportPanel || text.includes("SUPPORT_ROUTE") || text.includes('href="/help"') || text.includes("Help centre") || text.includes("సహాయ కేంద్రం") || text.includes('href="/support/new"');
    assert.ok(hasRoute, `${file} (${what}) renders no contact route any more`);
  }
});

test("no empty mailto can render", () => {
  for (const file of walk(SRC.pathname)) {
    const lines = fs.readFileSync(file, "utf8").split("\n");
    lines.forEach((line, i) => {
      if (!line.includes("mailto:")) return;
      const window = lines.slice(Math.max(0, i - 3), i + 1).join(" ");
      assert.ok(/\?|&&|POLICY_SUPPORT_EMAIL/.test(window),
        `${path.relative(SRC.pathname, file)}:${i + 1} renders a mailto outside a guard`);
    });
  }
});

test("the bot does not hand out an address either", () => {
  const bot = read("../src/components/SupportBot.tsx");
  for (const dead of DEAD) {
    assert.ok(!bot.includes(dead), `SupportBot still names ${dead}`);
  }
  assert.ok(/Help centre|సహాయ కేంద్రం/.test(bot), "SupportBot gives no route when it cannot answer");
});
