import {test,expect} from '@playwright/test';import fs from 'node:fs';

/**
 * The emoji face is a subset: 6,244 bytes carrying only the nine emoji this site renders.
 * Content comes from the database rather than from components, so a new emoji can appear on a
 * page without any code change - and a codepoint outside the face's unicode-range renders as a
 * tofu box. This test is the guard: it reads the range the CSS actually ships and fails if any
 * emoji on a public route falls outside it.
 */
const css=fs.readFileSync('src/app/emoji-font.css','utf8');
const range=(css.match(/unicode-range:([^;]+);/)||[])[1]||'';
const allowed=new Set<number>();
for(const part of range.split(',')){
  const m=part.trim().match(/^U\+([0-9A-Fa-f]+)(?:-([0-9A-Fa-f]+))?$/);
  if(!m)continue;
  const a=parseInt(m[1],16),b=m[2]?parseInt(m[2],16):a;
  for(let c=a;c<=b;c++)allowed.add(c);
}
const isEmoji=(c:number)=>(c>=0x1F300&&c<=0x1FAFF)||(c>=0x2600&&c<=0x27BF)||(c>=0x2B00&&c<=0x2BFF);
const ROUTES=['/','/en','/register','/pricing','/castes','/channels','/matches'];

test('the subsetted face is present and small',async({request})=>{
  const res=await request.get('/icons/fonts/manavivaha-emoji-v2.woff2');
  // Missing and oversized are different failures: one is a broken build, the other is a font
  // that was regenerated without the subset. Say which.
  expect(res.status(),'the subsetted emoji face is missing from the build: regenerate it with frontend/scripts/emoji/subset.py from manifest.json').toBe(200);
  expect((await res.body()).byteLength,'the emoji face is larger than a subset should be: manifest.json still lists the full codepoint set').toBeLessThan(12000);
});

for(const route of ROUTES)test(`every emoji on ${route} is inside the subsetted face`,async({page})=>{
  await page.route('**/api/**',r=>r.fulfill({json:{success:true,items:[]}}));
  await page.goto(route);await page.evaluate(()=>document.fonts.ready);
  const found=await page.evaluate(()=>[...new Set([...document.body.innerText].map(c=>c.codePointAt(0) as number))]);
  const missing=found.filter(c=>isEmoji(c)&&!allowed.has(c));
  expect(missing,`emoji outside the subsetted face: ${missing.map(c=>'U+'+c.toString(16).toUpperCase()).join(', ')} - add them to frontend/scripts/emoji/manifest.json and regenerate`).toEqual([]);
});
