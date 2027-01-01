import {test,expect} from './fixtures/api-stub-guard';
// Retired on 2026-12-11: the Arena-generated hindu-1..4 clips and their posters were removed
// because the generating service's terms do not cover public commercial hosting. The public
// contract these paths have to keep is that they are gone (404) and that the first-party still
// HeroBackdrop now renders is served with the right type.
const retired=['hindu-1.webm','hindu-2.webm','hindu-3.webm','hindu-4.webm','hindu-1.webp','hindu-2.webp','hindu-3.webp','hindu-4.webp'];
for(const name of retired)test(`retired scene ${name} is no longer served`,async({request})=>{
 expect((await request.get(`/scenes/${name}`)).status()).toBe(404);
});
test('the first-party neutral still is served as webp',async({request})=>{
 const r=await request.get('/editorial/mana-neutral-still.webp');
 expect(r.status()).toBe(200);
 expect(r.headers()['content-type']||'').toMatch(/^image\/webp/);
 expect((await r.body()).length).toBeGreaterThan(1000);
});
test('a missing scene file is still 404',async({request})=>{expect((await request.get('/scenes/does-not-exist.webm')).status()).toBe(404)});
