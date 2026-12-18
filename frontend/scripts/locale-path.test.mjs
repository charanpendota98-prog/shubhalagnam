import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import ts from 'typescript';import vm from 'node:vm';
const routes=JSON.parse(fs.readFileSync(new URL('../src/lib/locale-routes.json',import.meta.url),'utf8'));
const s=fs.readFileSync(new URL('../src/lib/locale-path.ts',import.meta.url),'utf8');const compiled=ts.transpile(s,{module:ts.ModuleKind.CommonJS});const context={exports:{},require:()=>({default:routes})};vm.runInNewContext(compiled,context);const {localeHref,hasEnglishRoute,baseLocalePath}=context.exports;
test('every published locale route has reversible query/hash-preserving mapping',()=>{for(const pattern of routes){const path=pattern.replace(/\[[^\]]+\]/g,'FICTIONAL');const en=path==='/'?'/en':'/en'+path;assert.equal(localeHref(path+'?a=1#b','en'),en+'?a=1#b');assert.equal(localeHref(en+'?a=1#b','te'),path+'?a=1#b');assert.equal(hasEnglishRoute(path),true)}});
test('external URLs, protocol-relative links, assets, APIs and unknown routes stay unchanged',()=>{for(const path of ['https://outside.invalid/register','//outside.invalid','mailto:test@fixture.invalid','tel:123','#main-content','/api/search/FICTIONAL','/photos/FICTIONAL.jpg','/cards/FICTIONAL.pdf','/unknown'])assert.equal(localeHref(path,'en'),path)});
test('prefix parsing does not confuse English with unrelated paths',()=>{assert.equal(baseLocalePath('/en/safety'),'/safety');assert.equal(baseLocalePath('/en'),'/');assert.equal(baseLocalePath('/enough'),'/enough');assert.equal(hasEnglishRoute('/search/a/b'),false)});

/* The two cases that used to live here asserted a STATIC LIST of routes that repaint in
   place. That list is gone: a page now decides for itself, by holding typed input or by
   declaring with data-lang-keep that it holds a result a reload would destroy. A unit test
   over a table of routes is a proxy for three real pages, so the facts moved to the specs
   that exercise them:
     contact-resolve   - holds a single-use token   - contact-qr.spec.ts
     review            - holds a counted read       - locale-restricted.spec.ts (URL stays, lang flips, reads stays 1)
     submitted registration - holds a verification code - registration-email-confirmation.spec.ts
   And /r/<code> deliberately NAVIGATES, because there the click IS the fetch.
   What remains here is the path arithmetic, which is what this file is actually for. */
