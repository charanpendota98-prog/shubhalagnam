import test from 'node:test';import assert from 'node:assert/strict';
import {loadPricingSnapshot} from '../src/lib/pricing-snapshot.mjs';
const data=[{plans:[{code:'FREE',price:0,validity_days:365},{code:'S_99',price:99,validity_days:30}],addons:[{code:'A',price:49}]},{success:true,offers:[{code:'X',title:'Synthetic',flat_off:5}]},{success:true,banners:[{id:'B',text_en:'Synthetic announcement'}]},{success:true,mode:'unconfigured'},{success:true,tiers:{SPOT_3:{price:149,days:3},SPOT_7:{price:199,days:7},SPOT_30:{price:499,days:30}}}];
test('delayed independent reads settle before exposing one initial pricing snapshot',async()=>{let resolve=[],calls=[],settled=false;const result=loadPricingSnapshot('http://synthetic',async(url,options)=>{const n=calls.length;calls.push({url,options});return new Promise(r=>resolve[n]=()=>r({ok:true,json:async()=>data[n]}))}).then(d=>{settled=true;return d});assert.equal(calls.length,5);resolve[0]();resolve[2]();resolve[3]();await new Promise(r=>setImmediate(r));assert.equal(settled,false);resolve[1]();resolve[4]();const snapshot=await result;assert.deepEqual(snapshot.plans,data[0].plans);assert.deepEqual(snapshot.offers,data[1].offers);assert.deepEqual(snapshot.banners,data[2].banners);assert.equal(snapshot.noticesUnavailable,false);assert.equal(snapshot.paymentMode,"unconfigured");assert.equal(snapshot.spotlightFromPrice,149);assert.ok(calls.every(c=>c.options.cache==='no-store'&&c.options.signal));});
test('catalogue failures never substitute stale purchase cards',async()=>{const d=await loadPricingSnapshot('http://synthetic',async()=>({ok:false}));assert.equal(d.plans,null);assert.equal(d.paymentMode,"unknown");assert.deepEqual(d.addons,[]);assert.equal(d.noticesUnavailable,true);assert.equal(d.spotlightFromPrice,null)});
test('partial notice failure is explicit and preserves the current catalogue',async()=>{let n=0;const d=await loadPricingSnapshot('http://synthetic',async()=>{const i=n++;if(i===1)throw Error('synthetic network');return {ok:true,json:async()=>data[i]}});assert.deepEqual(d.plans,data[0].plans);assert.deepEqual(d.offers,[]);assert.deepEqual(d.banners,data[2].banners);assert.equal(d.noticesUnavailable,true)});

test("configured provider state is not upgraded to live approval",async()=>{for(const mode of ["razorpay","manual_upi","unknown_mode"]){let n=0;const d=await loadPricingSnapshot("http://synthetic",async()=>({ok:true,json:async()=>++n===4?{success:true,mode}:data[n-1]}));assert.equal(d.paymentMode,mode==="unknown_mode"?"unknown":mode)}});

// The spotlight card quotes a price. It must be the cheapest published tier and
// must follow that tier when it moves, in both directions, rather than a number
// typed into the page.
const withTiers=tiers=>{let n=0;return loadPricingSnapshot('http://synthetic',async()=>{const i=n++;return {ok:true,json:async()=>i===4?{success:true,tiers}:data[i]}})};
const tier=(p,days)=>({price:p,days});
test('spotlight figure is the cheapest published tier, not a typed-in number',async()=>{
 assert.equal((await withTiers({SPOT_3:tier(99,3),SPOT_7:tier(199,7),SPOT_30:tier(499,30)})).spotlightFromPrice,99);
 assert.equal((await withTiers({SPOT_3:tier(149,3),SPOT_7:tier(199,7),SPOT_30:tier(499,30)})).spotlightFromPrice,149);
 // the figure follows whichever tier is actually cheapest, not the 3-day code
 assert.equal((await withTiers({SPOT_3:tier(250,3),SPOT_7:tier(199,7),SPOT_30:tier(499,30)})).spotlightFromPrice,199);
 // a free or broken tier cannot become the quoted price
 assert.equal((await withTiers({SPOT_3:tier(0,3),SPOT_7:tier('free',7),SPOT_30:tier(499,30)})).spotlightFromPrice,499);
});
test('spotlight figure is absent rather than guessed when the tiers cannot be read',async()=>{
 const d=await loadPricingSnapshot('http://synthetic',async(url)=>({ok:url.includes('/api/spotlight/rates')?false:true,json:async()=>data[url.includes('/api/plans')?0:url.includes('/api/offers')?1:url.includes('/api/cms')?2:3]}));
 assert.equal(d.spotlightFromPrice,null);
});
