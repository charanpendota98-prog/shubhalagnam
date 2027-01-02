/**
 * Runs once, when the server process boots - before it accepts traffic.
 *
 * WHY THIS EXISTS. The front proxies /api, /docs, /openapi.json, /cards, /photos, /voice and
 * /metrics to the backend, and it now resolves that backend when it starts instead of when it
 * was built (lib/backend-origin.mjs). A process that starts without the origin would serve a
 * site whose every API call fails while every page still renders: the failure would look like
 * a backend outage, not a missing variable. So the missing variable is made a startup refusal
 * with a name, the same way the build refuses one instead of baking localhost:8000.
 *
 * The deploy path already agrees: deploy/host/mv-preflight-flip.sh refuses to start a front
 * with no BACKEND_URL in its environment, so a process that dies here is reporting the same
 * fact the flip would have reported, one step earlier and in the process's own words.
 */
export async function register() {
  // The proxy runs in the Node.js runtime, and so does the server this guards. Nothing to do
  // in an edge compilation, where process.env is not the serving process's environment.
  if (process.env.NEXT_RUNTIME !== "nodejs") return;

  const {assertBackendOriginAtStartup} = await import("./lib/backend-origin.mjs");
  const verdict = assertBackendOriginAtStartup();
  if (!verdict.refused) return;

  // Throw, and let the server fail to start. Next awaits register() inside prepare(), before
  // it listens (next-server: ensureInstrumentationRegistered, instrumentation-globals.
  // external.js), so this rejects the startup with the message below rather than leaving a
  // process that answers every API call with an error. Not an exit call: this file is also
  // compiled for the Edge runtime, where that call is unsupported and Turbopack warns about
  // it on every build - a warning on a healthy build is a warning nobody reads.
  throw new Error(
    [
      "",
      "THE FRONT CANNOT START: no backend origin.",
      "",
      verdict.problem,
      "",
      "The front proxies /api, /docs, /openapi.json, /cards, /photos, /voice and /metrics to",
      "the backend named by BACKEND_URL, resolved when this process starts so that one artefact",
      "can be started against any colour. Set it in the process environment, for example:",
      "  BACKEND_URL=http://127.0.0.1:8038",
      "",
    ].join("\n"),
  );
}
