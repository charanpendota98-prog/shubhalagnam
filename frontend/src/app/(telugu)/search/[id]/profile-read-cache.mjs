/**
 * One read per request, shared by every server-side caller of a profile.
 *
 * Why this exists: the profile route read /api/search/{id} three times for one page
 * view — the telugu layout's generateMetadata and its render each asked for the state,
 * and the page's own generateMetadata asked for the profile. The read is deliberately
 * no-store (a profile can be deleted between renders), and a no-store fetch is opted out
 * of React's request memoization, so nothing collapsed the three.
 *
 * React 18 is what this app builds against and it has no cache(), so the scope is stated
 * explicitly by the caller: `scope()` returns a per-request object (next/headers does
 * this — one Headers instance per request). A WeakMap keyed on that object is
 * request-scoped by construction: nothing survives the request and nothing is shared
 * between two visitors.
 *
 * The cache holds the settled OUTCOME, never a Response: a body can only be read once.
 *
 * @template T
 * @param {{scope: () => Promise<object | null> | object | null, read: (id: string) => Promise<T>}} io
 */
export function createProfileReader({ scope, read }) {
  const perRequest = new WeakMap();
  const withoutScope = new Map();

  return async function readProfile(id) {
    let key = null;
    try {
      key = await scope();
    } catch {
      key = null;
    }
    // No request scope (a static build, or a caller outside a request): keep the old
    // behaviour of one read per call rather than invent a cache with no lifetime.
    if (!key || (typeof key !== "object" && typeof key !== "function")) {
      const hit = withoutScope.get(id);
      if (hit) return hit;
      const pending = read(id);
      withoutScope.set(id, pending);
      pending.then(
        () => withoutScope.delete(id),
        () => withoutScope.delete(id),
      );
      return pending;
    }
    let seen = perRequest.get(key);
    if (!seen) {
      seen = new Map();
      perRequest.set(key, seen);
    }
    const hit = seen.get(id);
    if (hit) return hit;
    const pending = read(id);
    seen.set(id, pending);
    return pending;
  };
}
