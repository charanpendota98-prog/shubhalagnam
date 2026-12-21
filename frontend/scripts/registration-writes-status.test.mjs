// A registered profile must carry the state it is in, explicitly.
// Registration used to leave status unwritten and rely on "not approved" meaning
// the same thing. It does not: the owner's own profile payload then carried no
// status at all, so every consumer that read status saw nothing - which is how
// the pending badge in #533 became unreachable for every new member.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const api = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

test("registration writes status pending", () => {
  const start = api.indexOf("async def register(");
  assert.ok(start > 0, "register endpoint not found");
  const end = api.indexOf("\n@app.", start);
  const body = api.slice(start, end);
  assert.match(
    body,
    /"is_approved": False,[^]*?"status": "pending",/,
    "the registration record must write status \"pending\" next to is_approved",
  );
});
