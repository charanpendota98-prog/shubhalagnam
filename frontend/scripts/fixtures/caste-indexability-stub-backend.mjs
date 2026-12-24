/**
 * The backend the caste indexability guard needs: one community with a listing, one it
 * refuses to answer for, and every other one empty. The rule lives in
 * caste-indexability-fixture.mjs so the guard expects exactly what this serves - a page
 * that is empty here cannot quietly stop being empty there.
 */
import http from "node:http";
import { snapshotFor } from "./caste-indexability-fixture.mjs";

http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  res.setHeader("content-type", "application/json");
  if (url.pathname === "/internal/community-snapshot") {
    const caste = url.searchParams.get("caste") || "";
    const gender = url.searchParams.get("gender") || "";
    const district = url.searchParams.get("district") || "";
    const answer = snapshotFor({ caste, gender, district });
    res.statusCode = answer.status;
    return res.end(JSON.stringify(answer.body));
  }
  if (/^\/api\/orgs\/[^/]+$/.test(url.pathname)) { res.statusCode = 404; return res.end(JSON.stringify({ detail: "Community organization portal not found." })); }
  if (/^\/api\/cms\/pages\/[^/]+$/.test(url.pathname)) { res.statusCode = 404; return res.end(JSON.stringify({ detail: "Page dorakaledu" })); }
  if (url.pathname === "/api/cms/pages") { res.statusCode = 200; return res.end(JSON.stringify({ success: true, pages: [] })); }
  res.statusCode = 200; res.end(JSON.stringify({ success: true }));
}).listen(8000, "127.0.0.1", () => console.log("stub on 8000"));
