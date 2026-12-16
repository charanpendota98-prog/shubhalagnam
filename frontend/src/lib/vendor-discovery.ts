export function hasPublishedVendors(value: unknown): boolean {
  if (!value || typeof value !== "object") return false;
  const { success, active } = value as { success?: unknown; active?: unknown };
  return success === true && typeof active === "number" && Number.isSafeInteger(active) && active > 0;
}

/** The public backend computes active from its published-listing predicate. */
export async function readVendorDiscovery(origin = "", signal?: AbortSignal): Promise<boolean> {
  try {
    const res = await fetch(`${origin}/api/vendors/stats`, {
      cache: "no-store", signal: signal || AbortSignal.timeout(1500),
    });
    return res.ok && hasPublishedVendors(await res.json());
  } catch {
    return false;
  }
}
