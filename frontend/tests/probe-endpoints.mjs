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
