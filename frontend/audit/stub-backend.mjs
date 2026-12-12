// Local-only stub API so pages render their empty/neutral states during a
// copy audit. Returns permissive empty payloads; never used in production.
import http from "node:http";

const EMPTY = {
  success: true,
  ok: true,
  items: [],
  results: [],
  profiles: [],
  members: [],
  matches: [],
  requests: [],
  notifications: [],
  vendors: [],
  stories: [],
  events: [],
  districts: [],
  castes: [],
  blogs: [],
  posts: [],
  plans: [],
  orders: [],
  payments: [],
  channels: [],
  total: 0,
  count: 0,
  page: 1,
  pages: 0,
  credits: 3,
  balance: 3,
  status: "ok",
  language: "te",
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://localhost");
  if (url.pathname === "/api/health") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "ok", ok: true }));
    return;
  }
  res.writeHead(200, { "content-type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(EMPTY));
});

server.listen(8000, "127.0.0.1", () => console.log("stub backend on 8000"));
