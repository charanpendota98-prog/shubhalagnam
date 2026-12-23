#!/usr/bin/env node
/**
 * Open, update or close the one issue that carries a nightly failure.
 *
 * The nightly (nightly-live.yml) checks things the merge gate cannot: the legal
 * clocks and the banned-copy rules on the SERVED pages, and the sitemap dates
 * against full history. A red run in the Actions tab is a log nobody opens, so
 * the failure is also written to an issue: one issue, labelled "nightly", kept
 * up to date while it is red and closed by the first green run after it.
 *
 * One issue rather than one per failure, because a nightly that files an issue a
 * night trains everyone to ignore the label. The body names the jobs that failed
 * and links the run, so the issue is the whole report.
 *
 * Usage (the alert job in nightly-live.yml):
 *   node scripts/nightly-alert.mjs --served failure --repo success
 *
 * Environment: GITHUB_TOKEN (issues: write), GITHUB_REPOSITORY (owner/repo),
 * GITHUB_RUN_URL (optional, the run this is reporting).
 *
 * The decision is a pure function so it can be tested without a network:
 * frontend/scripts/nightly-alert-wiring.test.mjs asserts what it does in each
 * state, and that the workflow still calls it with issues: write. Without that
 * test the alert is the one part of the nightly with no guard on it, which is
 * the same shape as every uninvoked guard this repository has already found.
 */
import process from "node:process";

const LABEL = "nightly";
const TITLE = "nightly-live: the served pages or the repository checks are failing";

export function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i];
    if (!key.startsWith("--")) throw new Error(`unexpected argument: ${key}`);
    const value = argv[i + 1];
    if (value === undefined || value.startsWith("--")) throw new Error(`--${key.slice(2)} needs a value`);
    out[key.slice(2)] = value;
    i += 1;
  }
  return out;
}

/** What to do, given the two job results and whether an issue is already open. */
export function decide({ served, repo, runUrl = "", openIssue = null }) {
  const failed = [
    ["served", served],
    ["repo", repo],
  ]
    .filter(([, result]) => result !== "success")
    .map(([name, result]) => `${name}=${result}`);

  if (failed.length === 0) {
    return openIssue ? { action: "close", number: openIssue, comment: "Green again; closing." } : { action: "none" };
  }

  const body = [
    `The nightly run reported: ${failed.join(", ")}.`,
    "",
    "What it checks, and why each one is here rather than in the merge gate:",
    "",
    "- **served** - `scripts/legal-clocks-served.py` asserts the two grievance clocks on the",
    "  SERVED legal pages (24-hour acknowledgement, 15-day resolution), and",
    "  `scripts/check-served-copy.mjs` asserts the two copy claims Cherry ruled out",
    "  (per-request pricing, Aadhaar/PAN verification) on served bytes.",
    "  `scripts/caste-slug-redirects-served.mjs` asserts that a renamed community address",
    "  still answers a permanent redirect to its new one, and that the new address claims",
    "  itself; a dropped redirect is a hundred quiet 404s and a green repository. All three",
    "  need a deployed site, so none of them can run in ci.yml.",
    "- **repo** - `scripts/sitemap-dates.mjs --check` dates every route from the last commit",
    "  that changed the files rendering it, so it needs full history; the gate's checkout",
    "  is depth 2 and would answer with the wrong dates.",
    "",
    "The failing job's log is the detail; this issue is the pointer.",
    runUrl ? `\nRun: ${runUrl}` : "",
  ]
    .filter(Boolean)
    .join("\n");

  return openIssue
    ? { action: "update", number: openIssue, title: TITLE, body }
    : { action: "open", title: TITLE, body, labels: [LABEL] };
}

async function api(method, path, payload) {
  const token = process.env.GITHUB_TOKEN;
  const repository = process.env.GITHUB_REPOSITORY;
  if (!token || !repository) throw new Error("GITHUB_TOKEN and GITHUB_REPOSITORY are required");
  const response = await fetch(`https://api.github.com/repos/${repository}${path}`, {
    method,
    headers: {
      authorization: `Bearer ${token}`,
      accept: "application/vnd.github+json",
      "content-type": "application/json",
    },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${method} ${path} answered ${response.status}: ${text.slice(0, 200)}`);
  }
  return response.json();
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const open = await api("GET", `/issues?labels=${LABEL}&state=open&per_page=1`);
  const openIssue = Array.isArray(open) && open.length ? open[0].number : null;
  const plan = decide({ served: args.served, repo: args.repo, runUrl: args["run-url"] || process.env.GITHUB_RUN_URL, openIssue });

  if (plan.action === "none") {
    console.log("nightly-alert: green, and no open issue to close");
    return;
  }
  if (plan.action === "open") {
    const created = await api("POST", "/issues", { title: plan.title, body: plan.body, labels: plan.labels });
    console.log(`nightly-alert: opened #${created.number}`);
    return;
  }
  if (plan.action === "update") {
    await api("PATCH", `/issues/${plan.number}`, { title: plan.title, body: plan.body });
    console.log(`nightly-alert: updated #${plan.number}`);
    return;
  }
  await api("POST", `/issues/${plan.number}/comments`, { body: plan.comment });
  await api("PATCH", `/issues/${plan.number}`, { state: "closed" });
  console.log(`nightly-alert: closed #${plan.number}`);
}

const invokedDirectly = process.argv[1] && process.argv[1].endsWith("nightly-alert.mjs");
if (invokedDirectly) {
  main().catch((error) => {
    console.error(`nightly-alert: FAILED to report the nightly's result: ${error.message}`);
    process.exit(1);
  });
}
