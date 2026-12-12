// Latin-word scan over the rendered Telugu DOM text.
//   node audit/scan.mjs <dir> [--json] [--allow-file path]
// Reports every Latin-script token outside the allow-list, with context.
import fs from "node:fs";
import path from "node:path";

const dir = process.argv[2] || "/tmp/audit/before";
const jsonOut = process.argv.includes("--json");

// ---------------------------------------------------------------------------
// ALLOW-LIST. Every entry is a class of word that legitimately stays Latin on a
// Telugu page. Anything not listed here is reported as a hit.
// ---------------------------------------------------------------------------
export const ALLOW = {
  // Brand, product and legal names. Never translated.
  brand: ["mana", "vivaha", "manavivaha", "tsap", "ts", "ap", "telangana", "andhra", "pradesh"],
  // Payment providers, platforms and social channels that must stay verbatim.
  providers: [
    "upi", "razorpay", "cashfree", "phonepe", "paytm", "bhim", "npci", "visa", "mastercard", "rupay",
    "whatsapp", "telegram", "instagram", "youtube", "facebook", "gmail", "google", "play", "store",
    "android", "ios", "pwa", "link",
  ],
  // Formats, units, acronyms, identifiers.
  units: [
    "hd", "jpg", "jpeg", "png", "pdf", "mb", "kb", "gb", "km", "am", "pm", "otp", "qr", "id", "dob",
    "nri", "b2b", "b2c", "gst", "utr", "kyc", "sms", "url", "wifi", "no", "min", "max", "24x7", "b",
    "c", "d", "f", "g", "k", "m", "x",
  ],
  // Everyday English Cherry has said to keep (memory: manavivaha-ui-design,
  // scripts/i18n-audit.mjs ALLOWED_ENGLISH), plus the short UI words the site
  // already uses in Telugu sentences.
  everyday: [
    "login", "log", "in", "out", "sign", "signup", "register", "registration", "account", "profile",
    "profiles", "otp", "badge", "badges", "password", "phone", "mobile", "number", "email", "mail",
    "verified", "verification", "verify", "photo", "photos", "selfie", "app", "code", "plan", "plans",
    "pro", "free", "premium", "credit", "credits", "payment", "payments", "pay", "card", "online",
    "offline", "chat", "call", "message", "messages", "admin", "staff", "member", "members", "user",
    "users", "filter", "filters", "search", "save", "saved", "shortlist", "match", "matches",
    "matrimony", "matrimonial", "community", "caste", "religion", "age", "height", "place", "star",
    "rasi", "gothram", "horoscope", "referral", "refer", "invite", "reward", "rewards", "ok", "yes",
    "no", "new", "help", "support", "contact", "privacy", "policy", "terms", "settings", "setting",
    "dashboard", "report", "block", "unblock", "follow", "share", "download", "upload", "edit",
    "delete", "cancel", "submit", "next", "back", "home", "menu", "page", "tab", "tabs", "list",
    "view", "views", "click", "tap", "button", "form", "data", "internet", "status", "time", "date",
    "day", "days", "month", "year", "profile", "video", "audio", "name", "address", "city", "state",
    "open", "close", "more", "all", "and", "or", "vs", "top", "new", "live", "soon", "off", "on",
    "s", "t", "a", "an", "the", "of", "to", "for", "by", "at", "with", "from", "per", "rs", "inr",
  ],
};

const ALLOWED = new Set(Object.values(ALLOW).flat().map((w) => w.toLowerCase()));

// Tokens that are not copy: pure numbers, currency, times, handles, file names.
const NON_COPY = /^[0-9₹%.,:/+\-–—x×()]+$/i;
const HANDLE = /^@[a-z0-9_.]+$/i;

const LATIN = /[A-Za-z][A-Za-z0-9'’&.+_@\-]*/g;

function tokens(text) {
  return (text.match(LATIN) || []).map((t) => t.replace(/[.'’&+\-]+$/, ""));
}

const files = fs.readdirSync(dir).filter((f) => f.endsWith(".json") && !f.startsWith("_"));
const rows = [];
for (const file of files) {
  const data = JSON.parse(fs.readFileSync(path.join(dir, file), "utf8"));
  const route = data.route;
  const surfaces = {
    header: [data.headerText || "", ...(data.headerItems || [])],
    main: (data.mainText || "").split("\n").filter(Boolean),
    body: data.bodyText || [],
  };
  for (const [surface, texts] of Object.entries(surfaces)) {
    for (const text of texts) {
      for (const token of tokens(text)) {
        if (NON_COPY.test(token) || HANDLE.test(token)) continue;
        if (ALLOWED.has(token.toLowerCase())) continue;
        rows.push({ route, surface, token, context: text.slice(0, 200) });
      }
    }
  }
}

const byToken = new Map();
for (const row of rows) {
  const key = row.token.toLowerCase();
  if (!byToken.has(key)) byToken.set(key, { token: row.token, count: 0, routes: new Set(), samples: [] });
  const entry = byToken.get(key);
  entry.count += 1;
  entry.routes.add(row.route);
  if (entry.samples.length < 2) entry.samples.push(row.context);
}

const sorted = [...byToken.values()].sort((a, b) => b.count - a.count);

if (jsonOut) {
  fs.writeFileSync(
    path.join(dir, "_scan.json"),
    JSON.stringify({
      dir,
      routes: files.length,
      hits: rows.length,
      distinct: sorted.length,
      tokens: sorted.map((t) => ({ token: t.token, count: t.count, routes: [...t.routes].slice(0, 12), samples: t.samples })),
      rows,
    }, null, 2),
  );
}

console.log(`routes=${files.length} hits=${rows.length} distinct=${sorted.length}`);
for (const t of sorted) {
  console.log(`${String(t.count).padStart(5)}  ${t.token.padEnd(28)} ${[...t.routes].slice(0, 4).join(",")}  |  ${t.samples[0] || ""}`);
}
