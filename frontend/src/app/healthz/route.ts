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
  return Response.json({
    status: "ok",
    service: "manavivaha-web",
    buildId: readBuildId(),
    release: process.env.RELEASE_ID || null,
  });
}
