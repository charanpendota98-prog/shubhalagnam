import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
const src=path.resolve('src');
function files(dir){return fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?files(path.join(dir,e.name)):[path.join(dir,e.name)]);}
test('the shared layout owns the single main landmark and skip target',()=>{
 const layout=fs.readFileSync(path.join(src,'components/StaticLocaleShell.tsx'),'utf8');assert.match(layout,/<main id="main-content"/);
 assert.match(layout, /initialLang === "te" \? "ప్రధాన విషయానికి వెళ్లండి" : "Skip to main content"/);
 assert.match(fs.readFileSync(path.resolve(src,"app/(telugu)/layout.tsx"),"utf8"), /initialLang="te"/);assert.match(fs.readFileSync(path.resolve(src,"app/(english)/layout.tsx"),"utf8"), /initialLang="en"/);
 for(const file of files(src).filter(x=>x.endsWith('.tsx')&&!x.endsWith('/layout.tsx')&&!x.endsWith('/StaticLocaleShell.tsx'))){assert.doesNotMatch(fs.readFileSync(file,'utf8'),/<main(?:\s|>)/,file);}
});
test('brand link accessible name uses its bilingual visible text',()=>{
 const s=fs.readFileSync(path.join(src,'components/SiteHeader.tsx'),'utf8');const link=s.slice(s.indexOf('<Link href="/" className="flex items-center gap-2.5'),s.indexOf('{/* Desktop nav */}'));assert.ok(link.includes('brand-name-telugu'));assert.ok(link.includes('sr-only'));assert.ok(!link.includes('aria-label='));
});
test('terms renders a support route, and no mailbox that has not been verified',()=>{
 const s=fs.readFileSync(path.join(src,'app/(telugu)/terms/page-client.tsx'),'utf8');
 const facts=fs.readFileSync(path.join(src,'lib/policy-facts.ts'),'utf8');
 // The published mailbox bounced on 20 December 2026; the route is the Help centre.
 assert.ok(!/POLICY_SUPPORT_EMAIL = "manavivaha@gmail\.com"/.test(facts),'the dead mailbox is published again');
 assert.ok(s.includes('SUPPORT_ROUTE') || s.includes('Help centre'), 'terms renders no support route');
 assert.ok(s.includes('Business contact details'));
 assert.ok(!s.includes('SITE_CONFIG.owner.dateOfAcceptance'));
 assert.ok(!s.includes('Verified Digital Acceptance & Ownership Certificate'));
});
