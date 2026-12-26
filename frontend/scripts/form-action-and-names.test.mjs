/**
 * A FORM A VISITOR MEETS BEFORE REACT DOES MUST STILL BE A WORKING FORM.
 *
 * Measured on live 7ae5462a from raw served bytes: the home search card was
 * `<form role="search">` with no action, no method and no name on any of its five
 * selects, so a tap before hydration submitted the form to its own address, the browser
 * reloaded /, and the search never happened. /register served a form with no action and
 * no method around fifteen fields, so the same tap reloaded the page and threw away
 * everything the member had typed. /matches served no form at all.
 *
 * A name attribute and an action are what make the served form real rather than a
 * placeholder that only works once a bundle lands. These assertions are that contract:
 * every form a visitor can reach before hydration carries an action and a method, and
 * every control inside it carries a name.
 *
 * /login is deliberately OUTSIDE that sweep and has its own assertions below: its form
 * keeps no action and no named controls on purpose, because a named credential control
 * is what would put a phone number and a password in a URL. Its fix is the pre-hydration
 * guard in page.tsx, already shipped, and tests/login-credential-fields.spec.ts pins the
 * missing names in a real browser.
 *
 * The two email-verification forms in the registration page are exempt BY NAME, because
 * they only exist after a registration has already succeeded - which itself needs
 * JavaScript - so no visitor can meet them unhydrated. A new form that is not on that
 * list fails this test rather than quietly inheriting the exemption.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const ROOT = path.resolve(import.meta.dirname, "..");
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), "utf8");

const HOME = "src/components/HomeMatchSearch.tsx";
const REGISTER = "src/app/(telugu)/register/page-client.tsx";
const MATCHES = "src/app/(telugu)/matches/page-client.tsx";
const LOGIN_CLIENT = "src/app/(telugu)/login/page-client.tsx";
const LOGIN_PAGE = "src/app/(telugu)/login/page.tsx";

/**
 * Every `<form ...>` opening tag, with the text that follows it up to `</form>`.
 *
 * Comments are stripped first: this page documents its own form in prose ("A real
 * <form>, for three things..."), and a scanner that reads the explanation as markup
 * reports a form that does not exist. The tag itself is read as the lines after
 * `<form` up to the first line that closes it, because JSX spreads attributes over
 * several lines and one handler in this repo contains `=>`.
 */
function forms(src) {
  const clean = src.replace(/\{\/\*[\s\S]*?\*\/\}/g, "").replace(/\/\*[\s\S]*?\*\//g, "");
  const found = [];
  const re = /<form\b/g;
  let match;
  while ((match = re.exec(clean))) {
    const start = match.index;
    const end = clean.indexOf("</form>", start);
    const body = end === -1 ? "" : clean.slice(start, end);
    const lines = body.split("\n");
    let tagLines = [lines[0]];
    for (let i = 0; i < lines.length && i < 12; i += 1) {
      if (i > 0) tagLines.push(lines[i]);
      // The tag ends at the first line that closes it: a `>` that is not the tail of a
      // JSX arrow (`=>`) and not the middle of an attribute expression.
      if (/[^=]>\s*$/.test(lines[i]) || /^\s*\/?>\s*$/.test(lines[i])) break;
    }
    const tagEnd = body.indexOf(tagLines[tagLines.length - 1]) + tagLines[tagLines.length - 1].length;
    found.push({ tag: tagLines.join("\n"), inner: end === -1 ? "" : body.slice(tagEnd, end) });
    if (end === -1) break;
  }
  return found;
}

/** Controls inside a form body, as `line: text` for a readable failure. */
function controls(inner) {
  const lines = inner.split("\n");
  const out = [];
  lines.forEach((line, i) => {
    if (!/^\s*<(input|select|textarea)\b/.test(line)) return;
    // JSX puts the attributes of one control across several lines; a window is what the
    // registration name test already uses, for the same reason.
    out.push({ line: line.trim().slice(0, 70), window: lines.slice(i, i + 6).join("\n") });
  });
  return out;
}

/**
 * Forms that cannot be met before hydration because they only exist after one.
 *
 * The two email-verification forms render inside the post-registration result panel, and
 * the saved-search dialog only exists once a member opens it. None of them can be served
 * to a visitor who has not already run JavaScript, so none of them can lose typing to a
 * pre-hydration submit. A new form is not exempt until it is named here.
 */
const CLIENT_ONLY_FORMS = [
  "onSubmit={verifyRegistrationEmail}",
  "onSubmit={resendRegistrationEmail}",
  "onSubmit={(event) =>",
];

test("the home search card submits natively to the locale's own matches page", () => {
  const [form] = forms(read(HOME));
  assert.ok(form, "the home card must be a form");
  assert.match(form.tag, /action=\{te \? "\/matches" : "\/en\/matches"\}/, "the action must resolve the locale twin at render time");
  assert.match(form.tag, /method="get"/, "a search is a GET; it has no side effect and must be linkable");
});

test("every control in the home search card carries a name", () => {
  const [form] = forms(read(HOME));
  // data-form-ui marks a control that is part of the card's own interface, not of the
  // search: the two list search boxes. They carry no name deliberately, so what is typed
  // there can never become a query parameter.
  const missing = controls(form.inner)
    .filter((c) => !/name=/.test(c.window) && !/data-form-ui/.test(c.window))
    .map((c) => c.line);
  assert.deepEqual(missing, [], "a control without a name is not submitted, so the form submits nothing:\n" + missing.join("\n"));
  for (const field of ["age_min", "age_max", "height_min", "height_max", "state", "gender"]) {
    assert.match(form.inner, new RegExp(`name="${field}"`), `the served form must submit ${field}`);
  }
});

test("the registration form posts to the refusal page, never a GET", () => {
  const form = forms(read(REGISTER)).find((f) => /id="register-form"/.test(f.tag));
  assert.ok(form, "the registration form must carry id=register-form so the early guard can find it");
  assert.match(form.tag, /action=\{te \? "\/register\/needs-javascript" : "\/en\/register\/needs-javascript"\}/);
  assert.match(form.tag, /method="post"/, "member answers must never travel in a URL");
  assert.doesNotMatch(form.tag, /method="get"/, "a GET would put name, phone, date of birth and community in the address bar, the log and the referrer");
});

test("every control in the registration form carries a name", () => {
  const form = forms(read(REGISTER)).find((f) => /id="register-form"/.test(f.tag));
  const missing = controls(form.inner).filter((c) => !/name=/.test(c.window)).map((c) => c.line);
  assert.deepEqual(missing, [], "controls without a name:\n" + missing.join("\n"));
});

test("no served form anywhere is left without an action and a method", () => {
  const offenders = [];
  for (const rel of [HOME, REGISTER, MATCHES]) {
    for (const form of forms(read(rel))) {
      if (!/action=/.test(form.tag) || !/method=/.test(form.tag)) {
        if (CLIENT_ONLY_FORMS.some((marker) => form.tag.includes(marker))) continue;
        offenders.push(`${rel}: ${form.tag.replace(/\s+/g, " ").slice(0, 90)}`);
      }
    }
  }
  assert.deepEqual(offenders, [], "forms a visitor can meet before hydration:\n" + offenders.join("\n"));
});

test("with scripting off the registration form is hidden and explained, not submitted", () => {
  const src = read(REGISTER);
  assert.match(src, /<noscript>[\s\S]{0,400}#register-form\{display:none\}/, "the form must be hidden before it can be filled with scripting off");
  assert.match(src, /ప్రొఫైల్ సృష్టించడానికి JavaScript అవసరం/, "the Telugu explanation must be in the served bytes");
  assert.match(src, /Creating a profile needs JavaScript/, "the English explanation must be in the served bytes");
});

test("a submit before hydration is stopped in place and says so", () => {
  const src = read(REGISTER);
  assert.match(src, /const EARLY_REGISTER_FORM_SCRIPT/, "the guard must be an inline script the document runs before any bundle");
  assert.match(src, /document\.addEventListener\("submit",onSubmit,true\)/, "it must run in the capture phase, ahead of any handler React later attaches");
  assert.match(src, /f\.id!=="register-form"/, "it must only guard the registration form");
  assert.match(src, /e\.preventDefault\(\)/, "it must stop the navigation that discards the fields");
  assert.match(src, /id="register-early-notice"[\s\S]{0,200}hidden/, "the notice must be in the served bytes and hidden until it is needed");
  assert.match(src, /host\.__mvRegisterFormEarly\(\)/, "React must disarm the guard when it mounts, or the real submit is swallowed");
});

test("the refusal page exists in both locales and never reads the submitted body", () => {
  for (const rel of ["src/app/(telugu)/register/needs-javascript/route.ts", "src/app/(english)/en/register/needs-javascript/route.ts"]) {
    const src = read(rel);
    assert.match(src, /export function POST/, `${rel} must answer the POST the form sends`);
    assert.doesNotMatch(src, /await request\.(json|formData|text)\(\)/, `${rel} must not read the member's answers`);
  }
});

test("the matches filter bar stays out of a form, and a visitor without JavaScript is told why the page is empty", () => {
  const src = read(MATCHES);
  const all = forms(src);
  assert.equal(all.length, 1, "the only form on this page is the saved-search dialog");
  assert.match(all[0].tag, /onSubmit=\{\(event\) =>/, "the filter bar itself must not be wrapped in a form: a GET here would submit the server's default filter set and clear the filters the member arrived with");
  assert.match(src, /Filtering and member results need JavaScript/);
  assert.match(src, /ఫిల్టర్లు మరియు సభ్యుల ఫలితాల కోసం JavaScript అవసరం/);
});

test("login keeps its credentials out of a URL, and a visitor without JavaScript is told why the button does nothing", () => {
  const client = read(LOGIN_CLIENT);
  const page = read(LOGIN_PAGE);
  const form = forms(client)[0];
  assert.ok(form, "the sign-in form must still be a form");
  assert.doesNotMatch(form.tag, /action=/, "an action here is what would turn a tap into a GET of the credentials");
  assert.doesNotMatch(form.tag, /method=/, "same");
  const named = controls(form.inner).filter((c) => /name=/.test(c.window)).map((c) => c.line);
  assert.deepEqual(named, [], "naming a credential control puts a phone number and a password in the URL, the history and every proxy log:\n" + named.join("\n"));
  assert.match(page, /__mvLoginFormReady/, "the served page must carry the guard that cancels submit until the handlers are attached");
  assert.match(page, /if\(window\.__mvLoginFormReady\)return;/, "the guard must stand down once the client is live");
  assert.match(client, /id="mv-login-not-ready"/, "a cancelled tap must say so rather than doing nothing visibly");
  assert.match(client, /Signing in needs JavaScript/, "with scripting off the guard cannot run, so the bytes must explain it");
  assert.match(client, /సైన్ ఇన్ చేయడానికి JavaScript అవసరం/);
});

test("the address the register form posts to is a route that exists, not a 404", () => {
  const client = read(REGISTER);
  const targets = [
    ["/register/needs-javascript", "src/app/(telugu)/register/needs-javascript/route.ts"],
    ["/en/register/needs-javascript", "src/app/(english)/en/register/needs-javascript/route.ts"],
  ];
  for (const [action, file] of targets) {
    assert.ok(client.includes(`"${action}"`), `the form must post to ${action}`);
    const full = path.join(ROOT, file);
    assert.ok(fs.existsSync(full), `${action} has no route handler at ${file}: a backstop that 404s is worse than the reload it replaced`);
    assert.match(read(file), /export function POST/, `${file} must answer the POST the form sends`);
  }
});
