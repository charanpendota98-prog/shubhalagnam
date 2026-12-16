// Guard for the two register defects.
//
// 1. The five step tabs must not offer steps that cannot be taken: only a
//    completed step is a control, the active step is where the member already
//    is, and a future step is plain text, so nothing focusable does nothing.
// 2. There is one submit, at the end, after consent, disabled until the form is
//    valid. It must not sit above the fields it submits.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const client = readFileSync(join(here, "..", "src", "app", "(telugu)", "register", "page-client.tsx"), "utf8");

test("only a completed step is a button", () => {
  assert.match(client, /if \(done\) \{\s*return \(\s*<button/, "a completed step must stay clickable");
  assert.match(client, /return \(\s*<div key=\{s\.n\} aria-current=\{active \? "step" : undefined\} className=\{shell\}>/, "the active and future steps must not be buttons");
  assert.ok(!/onClick=\{\(\) => \{\s*if \(s\.n < step\) setStep\(s\.n\);\s*\}\}/.test(client), "the old do-nothing button handler is still there");
});

test("a future step cannot be reached by keyboard", () => {
  const start = client.indexOf("{registrationSteps.map((s) => {");
  const stepper = client.slice(start, client.indexOf("Main Layout", start));
  const buttons = stepper.split("\n").filter((line) => line.includes("<button"));
  assert.equal(buttons.length, 1, `the stepper renders ${buttons.length} buttons, expected only the completed one`);
});

test("there is exactly one submit control, and it lives at the end", () => {
  const submits = [...client.matchAll(/data-testid="register-submit"/g)].length;
  assert.equal(submits, 1, `found ${submits} submit controls`);
  assert.ok(!/ఇప్పుడే సబ్మిట్|Submit now/.test(client), "a second, early submit is still rendered");
  assert.match(client, /\{step < 5 \? \(/, "the submit must be the alternative to Next, not a sibling of it");
});

test("the submit is disabled until the form is valid and consent is given", () => {
  assert.match(client, /const finalStepErrors = step === 5 \? \[1, 2, 3, 4, 5\]\.flatMap\(\(stepNumber\) => validateStep\(stepNumber\)\) : \[\];/);
  assert.match(client, /const canSubmitFinal = finalStepErrors\.length === 0 && !!f\.consent_confirmed;/);
  assert.match(client, /disabled=\{busy \|\| photoPreparing \|\| !canSubmitFinal\}/);
  assert.match(client, /aria-describedby=\{!canSubmitFinal \? "mv-register-submit-blocked" : undefined\}/, "a disabled submit must say why");
});

test("a blocked submit lists the reasons instead of one generic line", () => {
  assert.match(client, /\{finalStepErrors\.map\(\(message\) => \(/, "every blocking reason must be listed, not the first few");
  assert.match(client, /Confirm consent to complete registration/);
});

test("the stepper sits above the form, not inside the step it submits", () => {
  const stepperAt = client.indexOf("mv-stepper");
  const headerAt = client.indexOf("mv-register-step-header");
  const submitAt = client.indexOf('data-testid="register-submit"');
  assert.ok(stepperAt > 0 && headerAt > stepperAt && submitAt > headerAt, "the order of stepper, step header and submit changed");
  assert.ok(!/mv-register-step-header[\s\S]{0,600}?executeSubmit/.test(client), "the step header still submits the form above its fields");
});
