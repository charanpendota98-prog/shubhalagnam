import { test, expect } from "./fixtures/api-watch";
import { CASTES, buildSlug } from "../src/lib/seo-pages";
import { SNAPSHOT_VARIANTS } from "./fixtures/community-snapshot-states.mjs";

/**
 * The community hub's count card, asserted as the sentence a visitor reads - in all
 * three states the snapshot endpoint can put it in.
 *
 * WHY THIS EXISTS
 * Every string caste-hub-copy-language.spec.ts asserts is template copy that renders in
 * all four snapshot states, and its absence regexes are satisfied by any page at all.
 * That is why it passed on 152 pages whose community count said it was unavailable: a
 * test that can only fail when the template changes is not a test of the page.
 *
 * The page has four states (src/app/(telugu)/castes/[slug]/caste-client.tsx), decided by
 * what the snapshot read returns: a count, zero, a withheld count, and the fallback for a
 * failed read. locale-restricted.spec.ts already asserts the counted sentence on four hub
 * routes, because the verifier answers three members. What nothing could render was the
 * ZERO state - the sentence a real visitor sees on a community with no approved profile,
 * measured on live 4f6f7bef - and the WITHHELD state, where the page must say the count is
 * unavailable rather than borrow a number or borrow the zero sentence.
 *
 * The state comes from tests/fixtures/community-snapshot-states.mjs, which the verifier
 * reads too, so the fixture and this spec cannot disagree about which community is which.
 * A community the site no longer has fails here rather than skipping: a fixture that
 * silently stopped covering a state is the defect this file is about.
 *
 * On an environment with a real backend these states are not the ones under test, and the
 * run says so at startup instead (tests/global-setup.ts, VISUAL_ALLOW_BACKEND).
 */

const SENTENCES = {
  zero: {
    en: "No approved profile in this community yet",
    te: "ఈ సమాజంలో ఇప్పుడు ఆమోదించిన ప్రొఫైల్ లేదు",
    says: "the community has no approved profile yet",
  },
  counted: {
    en: "approved profiles are recorded in this community",
    te: "ఆమోదించిన ప్రొఫైళ్లు ఈ సమాజంలో నమోదు ఉన్నాయి",
    says: "how many approved profiles the community has",
  },
  withheld: {
    en: "The current count is not available right now",
    te: "ప్రస్తుత లెక్క ఇప్పుడు అందుబాటులో లేదు",
    says: "that the count is not available",
  },
} as const;

/** One community per state: the two named in the fixture, plus a counted one. */
const CASES = [
  ...SNAPSHOT_VARIANTS.map((variant) => ({ state: variant.state as keyof typeof SENTENCES, name: variant.prefix })),
  { state: "counted" as const, name: "Reddy" },
];

for (const { state, name } of CASES) {
  const caste = CASTES.find((entry) => entry.name === name) ?? CASTES.find((entry) => entry.key === name.toLowerCase());
  if (!caste) {
    throw new Error(
      `the snapshot fixture names the community "${name}", which this site no longer has. ` +
        `Update tests/fixtures/community-snapshot-states.mjs and this spec together: a fixture ` +
        `that stops covering a state without saying so is the defect this check exists for.`,
    );
  }

  const slug = buildSlug(caste.key, "bride");
  const expected = SENTENCES[state];
  const others = (Object.keys(SENTENCES) as Array<keyof typeof SENTENCES>).filter((key) => key !== state);

  test(`hub ${name} (${state}) says ${expected.says}`, async ({ request }) => {
    const [te, en] = await Promise.all([request.get(`/castes/${slug}`), request.get(`/en/castes/${slug}`)]);
    expect(te.status(), `/castes/${slug} must be served, not error`).toBe(200);
    expect(en.status(), `/en/castes/${slug} must be served, not error`).toBe(200);

    const teBody = await te.text();
    const enBody = await en.text();

    // The half that catches a page rendering none of the three: the right sentence present.
    expect(enBody, `the English hub must say ${expected.says}`).toContain(expected.en);
    expect(teBody, `the Telugu hub must say the same thing in Telugu`).toContain(expected.te);

    // And the half that catches a page saying two things at once.
    for (const other of others) {
      expect(enBody, `the English hub also says ${SENTENCES[other].says}`).not.toContain(SENTENCES[other].en);
      expect(teBody, `the Telugu hub also says ${SENTENCES[other].says}`).not.toContain(SENTENCES[other].te);
    }

    // The card replaces one sentence, not the page: the copy the sibling spec guards is
    // still there underneath it, in the language the route asked for.
    expect(enBody, "the hub still renders its steps").toContain("external availability is not checked");
    expect(enBody, "the hub still renders its language").toContain('lang="en-IN"');
    expect(teBody, "the hub still renders its language").toContain('lang="te-IN"');
  });
}
