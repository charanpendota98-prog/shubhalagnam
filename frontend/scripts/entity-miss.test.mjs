import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';
import {ENTITY_MISS_TTL_MS,INTERNAL_ENTITY_PREFIX,PROBE_TIMEOUT_MS,PROFILE_NOT_FOUND,VENDOR_NOT_FOUND,classifyEntityStatus,entityProbePath} from '../src/lib/entity-miss.mjs';

// The proxy answers 404 for a vendor or profile id that the backend says does not exist,
// because a thrown notFound() cannot produce a document with a body in this app. These
// tests pin the two rules that make that safe, at the cause rather than at an effect.

test('only a definitive 404 becomes missing; every failure stays unknown',()=>{
  assert.equal(classifyEntityStatus(404),'missing');
  assert.equal(classifyEntityStatus(200),'present');
  assert.equal(classifyEntityStatus(201),'present');
  for(const status of [500,502,503,504,429,401,403,400,0,408]){
    assert.equal(classifyEntityStatus(status),'unknown',
      `status ${status} must never be reported as a missing entity`);
  }
});

test('a thrown or timed-out probe is unknown, not missing',()=>{
  // The proxy catches and assigns "unknown"; this pins the classification side of it.
  assert.notEqual(classifyEntityStatus(0),'missing');
});

test('a 404 that does not name a missing profile is not proof that a profile is missing',()=>{
  const detail=/profile[^.]*not found/i;
  assert.equal(classifyEntityStatus(404,'{"detail":"Profile not found"}',detail),'missing');
  assert.equal(classifyEntityStatus(404,'{"detail":"Unauthorized"}',detail),'unknown');
  assert.equal(classifyEntityStatus(404,'<html>not json</html>',detail),'unknown');
  assert.equal(classifyEntityStatus(500,'{"detail":"Profile not found"}',detail),'unknown',
    'a 500 that happens to mention the phrase is still a 500');
});

test('a 404 that does not name a missing vendor is not proof that a vendor is missing',()=>{
  // Both bodies are real, read on 21 December: the live API answers the first for an unknown
  // vendor id, the test fixture answers the second for an id it was never told about.
  assert.equal(classifyEntityStatus(404,'{"detail":"Active vendor listing not found"}',VENDOR_NOT_FOUND),'missing');
  assert.equal(classifyEntityStatus(404,'{"success":false,"detail":"Not Found"}',VENDOR_NOT_FOUND),'unknown',
    'a bare 404 from a backend that does not serve the path must not mark a vendor missing');
  assert.equal(classifyEntityStatus(404,'<html>404 page not found</html>',VENDOR_NOT_FOUND),'unknown');
  assert.equal(classifyEntityStatus(500,'{"detail":"Active vendor listing not found"}',VENDOR_NOT_FOUND),'unknown');
  // And the two families do not borrow each other's wording.
  assert.equal(classifyEntityStatus(404,'{"detail":"Approved active profile not found"}',VENDOR_NOT_FOUND),'unknown');
  assert.equal(classifyEntityStatus(404,'{"detail":"Active vendor listing not found"}',PROFILE_NOT_FOUND),'unknown');
});

test('the negative cache is short and stated',()=>{
  assert.equal(typeof ENTITY_MISS_TTL_MS,'number');
  assert.ok(ENTITY_MISS_TTL_MS>0&&ENTITY_MISS_TTL_MS<=300_000,
    `ENTITY_MISS_TTL_MS is ${ENTITY_MISS_TTL_MS}ms: a negative that outlives a deploy keeps a real page missing`);
});

test('only the two backend-backed families are probed, and never a real page under them',()=>{
  assert.equal(entityProbePath('/vendors/abc'),'/api/vendors/abc');
  assert.equal(entityProbePath('/en/vendors/abc'),'/api/vendors/abc');
  assert.equal(entityProbePath('/search/ts123'),'/internal/entity-exists/profile/TS123');
  assert.equal(entityProbePath('/en/search/ts123'),'/internal/entity-exists/profile/TS123');
  for(const p of ['/vendors','/en/vendors','/vendors/register','/vendors/campaign','/vendors/kit',
                  '/en/vendors/register','/search','/castes/reddy-bride-hyderabad','/blog/x','/']){
    assert.equal(entityProbePath(p),null,`${p} must not be probed as an entity`);
  }
});

test('the proxy uses the classifier instead of comparing status codes itself',()=>{
  const s=fs.readFileSync(new URL('../src/proxy.ts',import.meta.url),'utf8');
  assert.match(s,/classifyEntityStatus\(/,'the proxy must classify through lib/entity-miss');
  assert.match(s,/entityProbePath\(/);
  assert.match(s,/state==="missing"/);
  assert.match(s,/ENTITY_MISS_TTL_MS/);
  // The one status comparison allowed in the proxy is the search-detail read, and it must
  // not be the thing that decides missing on its own.
  assert.doesNotMatch(s,/if\(res\.status===404\)return NextResponse\.next\(\{status:404\}\)/,
    'a bare status check must not decide the 404: that is how a 500 becomes a missing page');
});

test('the profile probe never spends the public search budget',()=>{
  // The probe is issued by the Next server, so a read of /api/search/<id> was charged to one
  // shared per-IP bucket for every visitor: about ten profile views a minute emptied it and the
  // pages after that rendered without metadata. The probe must stay off that surface.
  for(const p of ['/search/ts123','/en/search/TS123','/search/1042']){
    const probe=entityProbePath(p);
    assert.ok(probe&&probe.startsWith(INTERNAL_ENTITY_PREFIX),`${p} probes ${probe}`);
    assert.doesNotMatch(probe,/^\/api\//,'the probe must not be an /api route');
  }
  // And the internal prefix must not be one the frontend rewrites to the backend, or the edge
  // would forward it and it would be reachable from outside this box.
  const cfg=fs.readFileSync(new URL('../next.config.mjs',import.meta.url),'utf8');
  const rewritten=['/api','/docs','/openapi.json','/cards','/photos','/voice','/metrics'];
  for(const prefix of rewritten){
    assert.notEqual(INTERNAL_ENTITY_PREFIX.replace(/\/$/,''),prefix,
      `${INTERNAL_ENTITY_PREFIX} collides with the rewritten prefix ${prefix}`);
    assert.ok(!INTERNAL_ENTITY_PREFIX.startsWith(prefix+'/'),
      `${INTERNAL_ENTITY_PREFIX} sits under the rewritten prefix ${prefix}`);
    assert.match(cfg,new RegExp(prefix.replace('.','\\.')),`${prefix} is still a rewrite prefix`);
  }
  // The proxy must read the JSON verdict rather than inferring missing from a status code.
  const s=fs.readFileSync(new URL('../src/proxy.ts',import.meta.url),'utf8');
  assert.match(s,/INTERNAL_ENTITY_PREFIX/,'the proxy must recognise the internal probe');
  assert.match(s,/verdict\.state==="missing"/,'only an explicit "missing" verdict may become a 404');
});

test('the probe cannot become the slow part of a page request',()=>{
  assert.equal(typeof PROBE_TIMEOUT_MS,'number');
  assert.ok(PROBE_TIMEOUT_MS>0&&PROBE_TIMEOUT_MS<=800,
    `PROBE_TIMEOUT_MS is ${PROBE_TIMEOUT_MS}ms: this probe is on the request path of every entity page`);
  // The shortest server-side backend timeout in the app is community-snapshot's 4000ms;
  // the probe must be well under it, or it adds latency to a slow path instead of bounding it.
  assert.ok(PROBE_TIMEOUT_MS<4000,`PROBE_TIMEOUT_MS ${PROBE_TIMEOUT_MS}ms is not below the page's own backend timeout`);
  const s=fs.readFileSync(new URL('../src/proxy.ts',import.meta.url),'utf8');
  assert.match(s,/AbortSignal\.timeout\(PROBE_TIMEOUT_MS\)/,'the proxy must bound the probe with the stated constant');
  assert.doesNotMatch(s,/AbortSignal\.timeout\(\d/,'no bare timeout number in the proxy: it must be the named constant');
});
