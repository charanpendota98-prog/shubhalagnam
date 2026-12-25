/**
 * The page a native registration POST lands on.
 *
 * THE FORM CANNOT BE SUBMITTED WITHOUT JAVASCRIPT, AND THIS SAYS SO OUT LOUD.
 * Registering runs the photo pipeline, the JSON API and the email verification, so a
 * form that submits itself without a client tree cannot create an account - and a GET
 * would be worse than useless, because it would put a member's name, phone, date of
 * birth and community in the address bar, the server log, the referrer and the browser
 * history. So the form carries method="post" and points here: the answers never enter a
 * URL, this page never reads the body, and the member is told the truth - no account was
 * created and nothing typed was saved - instead of being handed back a blank form with
 * fifteen fields gone.
 *
 * Reached only when the inline guard in the registration page never ran. With scripting
 * off the form is hidden by its own <noscript> and never submits at all.
 */
export type RefusalLang = "te" | "en";

const COPY = {
  te: {
    lang: "te-IN",
    title: "ప్రొఫైల్ సృష్టించలేదు",
    heading: "మీ ఖాతా సృష్టించబడలేదు",
    body: [
      "ప్రొఫైల్ సృష్టించడానికి JavaScript అవసరం. ఈ ఫారమ్ JavaScript లేకుండా పంపబడింది, కాబట్టి ఏమీ సేవ్ కాలేదు, ఏ ఖాతా తయారవలేదు.",
      "మీ బ్రౌజర్‌లో JavaScript ఆన్ చేసి, నమోదు పేజీని మళ్లీ తెరిచి ప్రయత్నించండి.",
    ],
    primary: {href: "/register", label: "నమోదు పేజీకి వెళ్లండి"},
    secondary: {href: "/contact", label: "సహాయం కావాలంటే మమ్మల్ని సంప్రదించండి"},
  },
  en: {
    lang: "en-IN",
    title: "Profile not created",
    heading: "Your account was not created",
    body: [
      "Creating a profile needs JavaScript. This form was sent without it, so nothing was saved and no account was made.",
      "Turn JavaScript on in your browser, open the registration page again and try once more.",
    ],
    primary: {href: "/en/register", label: "Go to the registration page"},
    secondary: {href: "/en/contact", label: "Contact us if you need help"},
  },
} as const;

function escapeHtml(value: string) {
  return value.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch] as string));
}

export function registrationRefusalPage(lang: RefusalLang) {
  const copy = COPY[lang];
  const html = `<!doctype html>
<html lang="${copy.lang}">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta name="robots" content="noindex"/>
<title>${escapeHtml(copy.title)} · Mana Vivaha</title>
<style>
  :root{color-scheme:light}
  body{margin:0;padding:24px;background:#fdf7f4;color:#3f2230;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;line-height:1.55}
  main{max-width:34rem;margin:0 auto;background:#fff;border:1px solid #e7c9a0;border-radius:18px;padding:22px}
  h1{font-size:1.25rem;margin:0 0 12px}
  p{margin:0 0 12px;font-size:.95rem}
  a{display:block;margin-top:10px;padding:12px 14px;border-radius:12px;text-align:center;font-weight:700;text-decoration:none}
  a.primary{background:#7A0C2E;color:#fff}
  a.secondary{border:1px solid #7A0C2E;color:#7A0C2E}
</style>
</head>
<body>
<main role="alert">
  <h1>${escapeHtml(copy.heading)}</h1>
  ${copy.body.map((line) => `<p>${escapeHtml(line)}</p>`).join("\n  ")}
  <a class="primary" href="${copy.primary.href}">${escapeHtml(copy.primary.label)}</a>
  <a class="secondary" href="${copy.secondary.href}">${escapeHtml(copy.secondary.label)}</a>
</main>
</body>
</html>`;
  return new Response(html, {
    status: 200,
    headers: {
      "content-type": "text/html; charset=utf-8",
      // A refusal is about this request, not a document worth keeping.
      "cache-control": "no-store, max-age=0",
      "x-robots-tag": "noindex",
    },
  });
}
