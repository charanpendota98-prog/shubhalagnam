import {readFileSync} from "node:fs";
import path from "node:path";

/**
 * Which build is actually serving this request.
 *
 * The ETag is not a build fingerprint: on 15 December the same ETag came back for two
 * different builds, which sent a verifier looking for a deploy that never happened. This
 * endpoint answers the question directly, so a probe does not have to guess from chunk
 * names in the HTML.
 */
export const dynamic = "force-dynamic";

function readBuildId(): string {
  if (process.env.NEXT_BUILD_ID) return process.env.NEXT_BUILD_ID;
  try {
    return readFileSync(path.join(process.cwd(), ".next", "BUILD_ID"), "utf8").trim();
  } catch {
    return "unknown";
  }
}

export function GET() {
  return Response.json(
    {
      status: "ok",
      service: "manavivaha-web",
      buildId: readBuildId(),
      // Baked in by next.config from the commit being built, so it cannot drift from
      // the artifact the way a start-time env var could.
      release: process.env.NEXT_RELEASE_ID || null,
    },
    // This endpoint answers "which build is serving", and an answer from a cache is an
    // answer about an older build. Next already sends no-store for a dynamic route, so
    // this line changes nothing today - it is here so the guarantee is the route's own
    // rather than a framework default that a config change could quietly drop, and the
    // test below fails if either the header or force-dynamic goes missing.
    {headers: {"Cache-Control": "no-store, max-age=0"}},
  );
}
