import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const css = fs.readFileSync('src/app/globals.css', 'utf8');

test('the home hero reserves its settled height at 1280 and up', () => {
  const rules = [...css.matchAll(/@media\s*\(min-width:\s*(\d+)px\)\s*\{[^}]*section\.wedding-editorial\s*\{([^}]*)\}/g)];
  const found = rules.filter((r) => /min-height/.test(r[2]));
  assert.equal(found.length, 1, 'exactly one scoped reserve on section.wedding-editorial');
  const [rule] = found;
  assert.equal(rule[1], '1280', 'the reserve is scoped to the width the defect appears at');
  const value = rule[2].match(/min-height:\s*(\d+)px/);
  assert.ok(value, 'min-height is a pixel value');
  // Measured settled heights: 1190 (te 1280), 1197 (en 1280), 1202 (en 1322),
  // 1195 (te 1322 and up), 1215 (en 1440). The reserve must cover the tallest,
  // because under-reserving leaves the shift and over-reserving only leaves space.
  assert.ok(Number(value[1]) >= 1215, `reserve ${value[1]}px is below the tallest measured settled height 1215px`);
});

test('the reserve is on the container, not the media or the card, and says why', () => {
  const start = css.indexOf('Home hero: the section reserves');
  assert.ok(start > 0, 'the rule carries its reasoning');
  const block = css.slice(start, css.indexOf('min-height: 1220px') + 40).replace(/\*\s*/g, ' ').replace(/\s+/g, ' ');
  assert.ok(block.includes('Reserving the media reserves nothing'), 'records why the media cannot be reserved');
  assert.ok(block.includes('455px'), 'records the card share of the growth');
  assert.ok(block.includes('1280 and up'), 'records why the rule is scoped rather than global');
  assert.ok(block.includes('English copy is taller'), 'records why the number is not the 1190 seen at 1280');
});
