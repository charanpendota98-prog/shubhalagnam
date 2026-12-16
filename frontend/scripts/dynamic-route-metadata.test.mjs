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
