// What the footer may print as a support address, and when.
//
// The rule this file exists to hold: an address may appear in the footer only when
// one is configured and verified. The previous support address hard-bounced on
// 20 December 2026 (delivery status failure, recipient does not accept mail), and a
// mailto to an address that bounces looks like a complaints route while silently
// swallowing the complaint. The address itself is not repeated here: the source guard
// in scripts/support-route.test.mjs refuses to let it back into any rendered file. POLICY_SUPPORT_EMAIL stays empty until a verified address is supplied,
// and policy-facts.ts refuses to publish one without adding it to
// VERIFIED_SUPPORT_ADDRESSES in the same change.
//
// Deliberately free of imports so both directions can be asserted by a plain node
// test without a bundler or a browser: no address configured means no mailbox in the
// footer, a configured address means one.

export function footerSupportAddress(
  configured?: string | null,
  published?: string | null,
): string | null {
  const supplied = String(configured ?? "").trim();
  if (supplied) return supplied;
  const policy = String(published ?? "").trim();
  return policy ? policy : null;
}
