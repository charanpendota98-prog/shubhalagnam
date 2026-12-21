/**
 * A stub site for the support-form guard's own test.
 *
 * The guard exists to fail on a shape this repo does not currently produce (a 200 HTML form
 * with nothing telling crawlers to stay out), so the only way to know it fails on that shape
 * is to serve it. Each MODE is one site the guard must judge differently.
 *
 *   MODE=absent          robots disallows /api/, the route 404s        -> pass
 *   MODE=disallowed      robots disallows /api/, the route serves HTML -> pass (covered)
 *   MODE=noindex         robots allows everything, HTML carries noindex -> pass (covered)
 *   MODE=header-noindex  as noindex, but in X-Robots-Tag               -> pass (covered)
 *   MODE=uncovered       robots allows everything, HTML has no noindex -> FAIL
 *   MODE=listed          as uncovered, and the sitemap lists the form  -> FAIL
 *
 * PORT=0 makes it print the port it took, so a test never fights another process for one.
 */
import http from "node:http";

const MODE = process.env.MODE || "absent";
const PORT = Number(process.env.PORT || 3499);
const FORM = "/api/support-bot/ticket-form";

const robots = () =>
  MODE === "uncovered" || MODE === "noindex" || MODE === "header-noindex" || MODE === "listed"
    ? "User-Agent: *\nAllow: /\n"
    : "User-Agent: *\nAllow: /\nDisallow: /api/\n";

const sitemap = () => {
  const urls = ["https://manavivaha.in", "https://manavivaha.in/contact", "https://manavivaha.in/help"];
  if (MODE === "listed") urls.push(`https://manavivaha.in${FORM}`);
  return `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls
    .map((url) => `<url><loc>${url}</loc></url>`)
    .join("")}</urlset>`;
};

const form = () =>
  `<!doctype html><html lang="en"><head><title>Support ticket</title>${
    MODE === "noindex" ? '<meta name="robots" content="noindex, follow">' : ""
  }</head><body><h1>Raise a ticket</h1><form method="post"><input name="subject"></form></body></html>`;

const server = http.createServer((request, response) => {
  const path = new URL(request.url, "http://stub").pathname;
  if (path === "/robots.txt") {
    response.writeHead(200, { "content-type": "text/plain" }).end(robots());
    return;
  }
  if (path === "/sitemap.xml") {
    response.writeHead(200, { "content-type": "application/xml" }).end(sitemap());
    return;
  }
  if (path === FORM) {
    if (MODE === "absent") {
      response.writeHead(404, { "content-type": "application/json" }).end('{"detail":"Not Found"}');
      return;
    }
    const headers = { "content-type": "text/html; charset=utf-8" };
    if (MODE === "header-noindex") headers["x-robots-tag"] = "noindex";
    response.writeHead(200, headers).end(form());
    return;
  }
  response.writeHead(404, { "content-type": "text/plain" }).end("not found");
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`PORT=${server.address().port}`);
});
