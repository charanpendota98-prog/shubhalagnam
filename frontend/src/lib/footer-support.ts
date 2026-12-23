// The address lives in one place so it can be changed in one place.
// The footer must show an address the support path actually receives.

export function footerSupportAddress(
  configured?: string | null,
  published?: string | null,
): string | null {
  const supplied = String(configured ?? "").trim();
  if (supplied) return supplied;
  const policy = String(published ?? "").trim();
  return policy ? policy : null;
}
