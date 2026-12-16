import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import path from 'node:path';
const SRC=new URL('../src/',import.meta.url).pathname;
const read=p=>fs.readFileSync(path.join(SRC,p),'utf8');
function walk(dir,out=[]){for(const e of fs.readdirSync(dir,{withFileTypes:true})){const full=path.join(dir,e.name);
  if(e.isDirectory())walk(full,out); else if(/\.(tsx|ts)$/.test(e.name))out.push(path.relative(SRC,full));}return out;}
const GATE_FILES=['app/(telugu)/me/page-client.tsx','components/ShortlistWorkspace.tsx','components/SavedSearchWorkspace.tsx'];

test('a page that gates on a member renders the id from the session, not from storage alone',()=>{
  for(const f of GATE_FILES){
    const s=read(f);
    assert.match(s,/useMemberId\(\)/,'gating surface must read the member id through useMemberId: '+f);
    assert.doesNotMatch(s,/localStorage\.getItem\("tsap_id"\)/,'gating surface must not read the id from localStorage: '+f);
    assert.doesNotMatch(s,/localStorage\.getItem\("tsap_last_id"\)/,'gating surface must not read the id from localStorage: '+f);
  }
});

test('the shared helper prefers the verified session id and keeps the stored id as fallback',()=>{
  const s=read('lib/member-id.ts');
  assert.match(s,/useSession\(\)/,'the helper must consult the verified session');
  assert.match(s,/authenticated && tsapId \? tsapId : stored/,'session id must win over the stored id');
  assert.match(s,/localStorage\.setItem\(KEY, tsapId\)/,'a stale stored id must be replaced by the verified one');
});

test('no component that renders AuthGate reads the member id straight out of localStorage',()=>{
  const offenders=[];
  for(const f of walk(SRC)){
    const s=fs.readFileSync(path.join(SRC,f),'utf8');
    if(!/AuthGate/.test(s))continue;
    if(/localStorage\.getItem\("tsap_id"\)/.test(s))offenders.push(f);
  }
  assert.deepEqual(offenders,[],'these gating components read the id from storage alone: '+offenders.join(', '));
});
