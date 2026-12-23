/**
 * The backend the caste indexability guard needs: one community with a listing, every
 * other one empty, and the two probe endpoints the 404 guard uses.
 *
 * "Reddy groom" is the community with somebody in it on purpose - the guard needs at least
 * one page in the other direction, or it would pass while proving only that empty pages are
 * noindexed.
 */
import http from "node:http";

http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  res.setHeader("content-type", "application/json");
  if (url.pathname === "/internal/community-snapshot") {
    const caste = url.searchParams.get("caste") || "";
    const gender = url.searchParams.get("gender") || "";
    const district = url.searchParams.get("district") || "";
    const hasListing = caste === "Reddy" && gender === "Groom" && !district;
    if (hasListing) {
      res.statusCode = 200;
      return res.end(JSON.stringify({ total: 1, counts_published: true, preview: [{ age: 30, marital_status: "Never Married", district: "Hyderabad", state: "Telangana", has_photo: false, selfie_recorded: false, id_recorded: false }] }));
    }
    res.statusCode = 200;
    return res.end(JSON.stringify({ total: 0, counts_published: true, preview: [] }));
  }
  if (/^\/api\/orgs\/[^/]+$/.test(url.pathname)) { res.statusCode = 404; return res.end(JSON.stringify({ detail: "Community organization portal not found." })); }
  if (/^\/api\/cms\/pages\/[^/]+$/.test(url.pathname)) { res.statusCode = 404; return res.end(JSON.stringify({ detail: "Page dorakaledu" })); }
  if (url.pathname === "/api/cms/pages") { res.statusCode = 200; return res.end(JSON.stringify({ success: true, pages: [] })); }
  res.statusCode = 200; res.end(JSON.stringify({ success: true }));
}).listen(8000, "127.0.0.1", () => console.log("stub on 8000"));
