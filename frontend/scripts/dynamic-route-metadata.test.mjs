import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';
const read=p=>fs.readFileSync(new URL('../src/app/'+p,import.meta.url),'utf8');
const TELUGU=/[\u0C00-\u0C7F]/;

// A dynamic English route that builds a concrete path ("/org/"+slug) cannot hit the
// localized copy map, which is keyed on static routes. translateMetadata then returns
// the Telugu original silently. Every such route must either declare its own English
// title or deliberately re-apply the base (data-driven) title.

const OWN_TITLE=/absolute\s*:/;
const REAPPLIES=/title\s*:\s*original\.title/;
// Data-driven routes: the base metadata already carries the record's own title.
const DATA_DRIVEN=new Set([
  '(english)/en/p/[slug]/layout.tsx',
  '(english)/en/vendors/[id]/layout.tsx',
  '(english)/en/r/[code]/layout.tsx',
]);

function enDynamicRoutes(){
  const root=new URL('../src/app/(english)/en/',import.meta.url);
  const out=[];
  const walk=dir=>{for(const e of fs.readdirSync(dir,{withFileTypes:true})){const full=new URL(e.name+(e.isDirectory()?'/':''),dir);
    if(e.isDirectory())walk(full);
    else if(/^(page|layout)\.tsx$/.test(e.name))out.push(full);}};
  walk(root);
  return out.filter(u=>{const s=fs.readFileSync(u,'utf8');return s.includes('translateMetadata(')&&/["']\/[a-z-]+\/["']\s*\+/.test(s);});
}

test('every English dynamic route localizes its title instead of inheriting the Telugu one',()=>{
  const routes=enDynamicRoutes();
  assert.ok(routes.length>=1,'expected at least one constructed-path English route');
  const offenders=[];
  for(const u of routes){
    const rel=u.pathname.split('/src/app/')[1];
    const s=fs.readFileSync(u,'utf8');
    if(OWN_TITLE.test(s)||REAPPLIES.test(s)||DATA_DRIVEN.has(rel))continue;
    offenders.push(rel);
  }
  assert.deepEqual(offenders,[],'these English dynamic routes inherit Telugu metadata: '+offenders.join(', '));
});

test('the English org portal states its own English copy',()=>{
  const s=read('(english)/en/org/[slug]/page.tsx');
  assert.match(s,OWN_TITLE);
  assert.doesNotMatch(s,TELUGU,'English org metadata must not contain Telugu script');
});

test('the English review link states its own English copy and stays noindex',()=>{
  const s=read('(english)/en/review/[token]/page.tsx');
  assert.match(s,/Family Biodata Review/);
  assert.doesNotMatch(s,TELUGU);
  assert.match(s,/index:\s*false/);
});

test('an unknown org portal answers 404 from the server, not 200 from the client',()=>{
  const s=read('(telugu)/org/[slug]/page.tsx');
  assert.match(s,/import \{notFound\} from "next\/navigation"/);
  assert.match(s,/notFound\(\)/);
  assert.match(s,/export default async function/,'the page must resolve the slug on the server');
});

test('only an explicit API 404 can make an org portal not-found',()=>{
  const s=read('(telugu)/org/[slug]/page.tsx');
  assert.match(s,/return res\.status === 404;/);
  assert.doesNotMatch(s,/res\.ok|res\.json\(\)/,'unexpected API bodies must not become false 404s');
});

test('the contact QR landing is noindex with its own canonical and is not a client page',()=>{
  const s=read('(telugu)/contact/resolve/page.tsx');
  assert.doesNotMatch(s,/^"use client"/m);
  assert.match(s,/index:\s*false/);
  assert.match(s,/canonical:\s*"https:\/\/manavivaha\.in\/contact\/resolve"/);
  const client=read('(telugu)/contact/resolve/page-client.tsx');
  assert.match(client,/^"use client"/m);
  assert.match(read('(english)/en/contact/resolve/page.tsx'),/index:\s*false/);
});

// ── SOFT 404 SWEEP, live ba9a4b5e ────────────────────────────────────────────────
// Nine dynamic routes were measured against ids that cannot exist. Three answered 200 and
// pretended the thing existed (/vendors/{id} with the directory's own title; /r/{code} and
// /review/{token} with an honest "invalid code" body). Six answered 404 but kept the site's
// home title in the tab, because a page's own generateMetadata is discarded when the page
// throws notFound(). Both halves are asserted here: the status comes from notFound() in a
// layout, the title from that same layout's generateMetadata.
const NOT_FOUND_LAYOUTS=[
  ['(telugu)/blog/[slug]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/blog/[slug]/layout.tsx','Page not found'],
  // /castes/[slug] is deliberately absent: its not-found status is decided in proxy.ts,
  // not by a thrown notFound(), and those files belong to the patch that owns the proxy
  // rule. Two mechanisms setting one status is how a route ends up with two answers.
  ['(telugu)/castes/p/[n]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/castes/p/[n]/layout.tsx','Page not found'],
  ['(telugu)/channels/p/[n]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/channels/p/[n]/layout.tsx','Page not found'],
  ['(telugu)/districts/p/[n]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/districts/p/[n]/layout.tsx','Page not found'],
];

test('an id that does not exist answers 404 with the localised not-found title, both widths of the route tree',()=>{
  const missing=[],untitled=[],noStatus=[];
  for(const [rel,title] of NOT_FOUND_LAYOUTS){
    let s;
    try{ s=read(rel); }catch{ missing.push(rel); continue; }
    if(!/notFound\(\)/.test(s)) noStatus.push(rel);
    if(!new RegExp('title:\\s*"'+title+'"').test(s)) untitled.push(rel);
  }
  assert.deepEqual(missing,[],'no server-side existence check on: '+missing.join(', '));
  assert.deepEqual(noStatus,[],'these layouts never call notFound(), so the route answers 200: '+noStatus.join(', '));
  assert.deepEqual(untitled,[],'these layouts 404 without naming the page: '+untitled.join(', '));
});

test('a vendor id the API cannot confirm is NOT reported as missing',()=>{
  const s=read('(telugu)/vendors/[id]/layout.tsx');
  // Only a definitive 404 from the API becomes "missing". An outage, a 500 or a network
  // error must stay "unknown" and render the page as before: a backend blip that reads
  // "this vendor does not exist" is a worse lie than the soft 404 being fixed.
  // A 404 counts only when its body names the missing vendor - the live API says
  // {"detail":"Active vendor listing not found"}, and a bare 404 (a proxy page, a CDN error,
  // a backend that does not serve the path) is not proof that a real vendor is gone.
  assert.match(s,/if \(res\.status === 404\) \{/);
  assert.match(s,/VENDOR_NOT_FOUND\.test\(body\) \? "missing" : "unknown"/);
  assert.match(s,/if \(!res\.ok\) return "unknown";/);
  assert.match(s,/catch \{\s*return "unknown";\s*\}/);
  // Two ways in: a 404 that names the vendor, and an ok response that carries no vendor record.
  assert.match(s,/return data\?\.vendor \? "exists" : "missing";/);
  // One wording, shared with the proxy, so the status and the body cannot drift apart.
  assert.match(s,/import \{ VENDOR_NOT_FOUND \} from "@\/lib\/entity-miss\.mjs";/);
  assert.doesNotMatch(s,/\} catch \{\s*return "missing"/,'a thrown fetch must not become a 404');
});

test('the referral landing stays a 200 and is not indexable',()=>{
  // The invite page is not a soft 404: an unknown code still gets the sentence that says so.
  // It is an indexable-URL defect instead, so the fix is a robots directive, not notFound().
  for(const rel of ['(telugu)/r/[code]/layout.tsx','(english)/en/r/[code]/layout.tsx']){
    const s=read(rel);
    assert.match(s,/index:\s*false/,'missing robots index:false in '+rel);
    assert.match(s,/follow:\s*false/,'missing robots follow:false in '+rel);
  }
  const page=read('(telugu)/r/[code]/page.tsx');
  assert.doesNotMatch(page,/notFound/,'the referral landing must keep its message, not 404');
  assert.match(page,/చెల్లదు/,'the invalid-code sentence is the reason this page stays 200');
});

// The two entity families whose status is decided in src/proxy.ts: the layout NAMES the page
// in the tab but must NOT throw. Measured on a production build: a notFound() thrown from
// these layouts serves Next's bare framework error document - no lang attribute, no header -
// which is the defect the route was being fixed for. Two mechanisms setting one status was
// the bug, and this is the guard that keeps it from coming back.
const PROXY_STATUS_LAYOUTS=[
  ['(telugu)/vendors/[id]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/vendors/[id]/layout.tsx','Page not found'],
  ['(telugu)/search/[id]/layout.tsx','పేజీ కనబడలేదు'],
  ['(english)/en/search/[id]/layout.tsx','Page not found'],
];

test('the entity layouts name the page but leave the 404 status to the proxy',()=>{
  const missing=[],throwing=[],untitled=[];
  for(const [rel,title] of PROXY_STATUS_LAYOUTS){
    let s;
    try{ s=read(rel); }catch{ missing.push(rel); continue; }
    if(/notFound\(\)\s*;/.test(s)) throwing.push(rel);
    if(!new RegExp('title:\\s*"'+title+'"').test(s)) untitled.push(rel);
  }
  assert.deepEqual(missing,[],'missing layout: '+missing.join(', '));
  assert.deepEqual(throwing,[],'these layouts throw notFound() while the proxy also sets the status: '+throwing.join(', '));
  assert.deepEqual(untitled,[],'these layouts do not name the not-found page: '+untitled.join(', '));
});
