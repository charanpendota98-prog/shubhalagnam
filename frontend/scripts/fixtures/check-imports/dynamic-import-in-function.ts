/* Both of these are expressions, not statements, and both are legal at any depth. A
 * guard that flagged them would be turned off within a week. */
export async function loadHeavy() {
  const mod = await import("./heavy.mjs");
  return mod.heavy;
}

export const here = import.meta.url;
