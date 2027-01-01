import {test,expect} from './fixtures/api-stub-guard';
import {apiDisplayMessage} from '../src/lib/api';
import words from './fixtures/error-code-words.json';

/**
 * A code is not a sentence, and a name is not a code.
 *
 * The first fix for the raw-`rate_limited`-on-screen defect rejected any candidate
 * shaped like CODE_WORD. That shape is also how members write real data:
 * ISOLATED_HINDU_GOTHRAM is a Gothram, Sai_Krishna_99 is a name, BUREAU_999 is a
 * product. Because the filter also ran over the explicit message_en field, and the
 * biodata page passes every field value through this helper with the field text as
 * message_en, an English member's Gothram became "Not available in English" on the
 * canvas, in the WhatsApp share text and in the downloaded JPG. The gate caught it in
 * biodata-religion-output.spec.ts; this file is the guard that names the rule.
 *
 * The rule, mirrored from the Telugu branch that already had it: the explicit human
 * fields (message_en, error_en, detail_en, ack_en, en) are taken as written, and only
 * the generic keys that can carry a bare code (message, detail, error, reason) are
 * filtered. No backend puts a code in an explicit _en field; codes arrive in error,
 * reason and detail. So the exemption loses nothing and the filter keeps every true
 * hit.
 *
 * Both lists live in fixtures/error-code-words.json so this file and any other
 * instrument test the same words rather than a sample of them.
 */

const FALLBACK_EN = "The request could not be completed. Please try again.";
const FALLBACK_TE = "చర్యను పూర్తి చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి.";

test("the fixture carries both directions", () => {
  expect(words.codes.length).toBeGreaterThan(30);
  expect(words.names.length).toBeGreaterThan(9);
  for (const name of words.names) expect(words.codes).not.toContain(name);
});

test("a bare code on a generic key is never shown as the message", () => {
  for (const code of words.codes) {
    // The shape that was live: the code in `error`, the sentence in Telugu only.
    expect(apiDisplayMessage({ error: code, message_telugu: FALLBACK_TE }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
    expect(apiDisplayMessage({ error: code }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
    expect(apiDisplayMessage({ reason: code }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
    expect(apiDisplayMessage({ detail: code }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
    expect(apiDisplayMessage({ message: code }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
    // One level down: detail.message is the generic key inside a nested detail object.
    expect(apiDisplayMessage({ detail: { message: code } }, false, FALLBACK_EN), code).toBe(FALLBACK_EN);
  }
});

test("a member's data that looks like a code passes through unchanged", () => {
  for (const name of words.names) {
    // The biodata path: the field value arrives as message_en.
    expect(apiDisplayMessage({ message_en: name }, false, FALLBACK_EN), name).toBe(name);
    // And as the nested explicit field.
    expect(apiDisplayMessage({ detail: { en: name } }, false, FALLBACK_EN), name).toBe(name);
    expect(apiDisplayMessage({ detail: { message_en: name } }, false, FALLBACK_EN), name).toBe(name);
  }
});

test("Telugu never falls through to a code either", () => {
  for (const code of words.codes) {
    expect(apiDisplayMessage({ error: code }, true, FALLBACK_TE), code).toBe(FALLBACK_TE);
  }
});

test("a real sentence on a generic key is still shown", () => {
  // The filter must not turn every generic key into the fallback.
  const sentence = "This profile is no longer available. Ask the member for a fresh ID.";
  expect(apiDisplayMessage({ error: sentence }, false, FALLBACK_EN)).toBe(sentence);
  expect(apiDisplayMessage({ detail: sentence }, false, FALLBACK_EN)).toBe(sentence);
});
