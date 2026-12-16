// Guard for STA-02 and STA-03.
//
// STA-02: a slow search must not look like an empty list. The results area shows
// a skeleton and the page reports that it is searching, without blocking the
// member's other controls.
// STA-03: a failed search says what failed, keeps the filters, and offers a retry.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "matches", "page-client.tsx"), "utf8");
const results = client.slice(client.indexOf("RIGHT COLUMN: MATCHES LIST"), client.indexOf("rows.map(renderCard)"));

test("STA-02: the loading state and the empty state are different branches", () => {
  assert.match(results, /\{sessionPending \? \(/);
  assert.match(results, /\) : loading \|\| searchPending \? \(\s*\{?skeletonCards\}?/, "loading must render the skeleton");
  assert.match(results, /\) : requestError \? \(/, "an error is its own branch, not an empty list");
  assert.match(results, /\) : rows.length === 0 \? \(/, "the empty state is its own branch");
});

test("STA-02: a search in progress is announced and does not block the page", () => {
  assert.match(client, /aria-busy=\{loading \|\| searchPending\}/, "the results area must say it is busy");
  assert.match(client, /aria-live="polite" aria-atomic="true"/, "the result count must be announced");
  assert.match(client, /loading \|\| searchPending\s*\?\s*\(te \? "వెతుకుతున్నాము…" : "Searching…"\)/, "the heading must say a search is running");
  const disabled = results.split("\n").filter((line) => /disabled=\{[^}]*loading[^}]*\}/.test(line));
  assert.deepEqual(disabled, [], "the filter controls must stay usable while a search runs");
});

test("STA-02: the auto-search decision is recorded, so the plan is not re-opened", () => {
  assert.match(client, /STA-02 decision, recorded so it is not re-opened: this page has no Search/);
  assert.match(client, /A button would add a tap for a/);
});

test("STA-03: the error says what failed, with the server's own status when there is one", () => {
  assert.match(client, /const \[requestErrorStatus, setRequestErrorStatus\] = useState<number>\(0\)/);
  assert.match(client, /if \(!r\.ok\) \{\s*if \(curId === reqId\.current\) setRequestErrorStatus\(r\.status\);/, "the status must be recorded before the throw");
  assert.match(client, /requestErrorStatus >= 400[\s\S]{0,200}The server did not answer this time/, "the error must be said in words a member uses");
  assert.match(client, /Quote this reference to support: \$\{requestErrorStatus\}/, "the status must be kept as a reference for support");
  assert.ok(!/the server answered \$\{requestErrorStatus\}/.test(client), "the status must not be used as the explanation");
  assert.match(client, /No answer came back\. The connection may have dropped\./, "a failure with no status must say that instead");
});

test("the error panel heading names the region instead of repeating the page heading", () => {
  assert.match(client, /<h3 className="text-base font-black text-slate-900">\{te \? "వెతుకుడు ఫలితాలు" : "Search results"\}<\/h3>/);
  assert.ok(!/సంబంధాలను లోడ్ చేయడంలో సమస్య/.test(client), "the panel still restates the failure");
});

test("STA-03: the error keeps the filters and offers a retry", () => {
  assert.match(client, /Your filters are still set\. Try again\./);
  assert.match(client, /మీరు పెట్టిన ఫిల్టర్లు అలాగే ఉన్నాయి\. మళ్లీ ప్రయత్నించండి\./);
  assert.match(results, /role="alert"[\s\S]{0,2000}onClick=\{\(\) => void fetchMatches\(\)\}/, "the error needs a retry that re-runs the same search");
  const errorBranch = results.slice(results.indexOf('role="alert"'), results.indexOf("rows.length === 0 ?"));
  for (const reset of [/setF\(/, /setFilters\(/, /clearAllFilters/]) {
    assert.ok(!reset.test(errorBranch), `the error branch resets filters: ${reset}`);
  }
});
