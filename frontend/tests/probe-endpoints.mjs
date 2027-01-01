/**
 * The two ports the read-count probe owns, in one place.
 *
 * The spec starts a stub backend and the playwright project starts an app instance
 * pointed at it. If those two numbers are written down twice they will drift, and the
 * failure that produces is a spec that counts zero reads and passes an assertion written
 * for a different number. One module, imported by both the config and the spec, is the
 * same shape the docs guard uses for its path list: the thing that must agree is
 * declared once.
 *
 * Both are outside the gate's own ports (3100 for the app, 8077 for the control
 * verifier) so this project can never talk to the shared instance by accident.
 */
export const PROBE_APP_PORT = 3210;
export const PROBE_BACKEND_PORT = 8210;
export const PROBE_BASE_URL = `http://127.0.0.1:${PROBE_APP_PORT}`;
export const PROBE_BACKEND_URL = `http://127.0.0.1:${PROBE_BACKEND_PORT}`;

/**
 * The second read-count-style instance: the same app and the same fixture, with
 * INTERNAL_SNAPSHOT_TOKEN configured on both ends.
 *
 * Why a second set of ports rather than an env var on the first: the point of the run is
 * that the token is SET, and a value that can be absent is a value that can be absent in
 * CI while the spec still passes. Two instances, two ports, one always tokenless and one
 * always token-protected, so neither can quietly become the other.
 */
export const TOKEN_APP_PORT = 3220;
export const TOKEN_BACKEND_PORT = 8220;
export const TOKEN_BASE_URL = `http://127.0.0.1:${TOKEN_APP_PORT}`;
export const TOKEN_BACKEND_URL = `http://127.0.0.1:${TOKEN_BACKEND_PORT}`;
/** A synthetic, non-secret fixture token. It guards a loopback fixture, nothing else. */
export const INTERNAL_PROBE_TOKEN = "fixture-internal-snapshot-token";
