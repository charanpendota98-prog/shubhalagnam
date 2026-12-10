import {test,expect} from '@playwright/test';
// Scene clips and posters are public static files: they must be HTTP 200 with the right type,
// not the 404 status the proxy gives unknown paths.
const files:[string,RegExp][]=[['hindu-1.webm',/^video\/webm/],['hindu-2.webm',/^video\/webm/],['hindu-3.webm',/^video\/webm/],['hindu-4.webm',/^video\/webm/],['hindu-1.webp',/^image\/webp/],['hindu-2.webp',/^image\/webp/],['hindu-3.webp',/^image\/webp/],['hindu-4.webp',/^image\/webp/]];
for(const [name,type] of files)test(`scene ${name} is 200 with the right content-type`,async({request})=>{
 const r=await request.get(`/scenes/${name}`);
 expect(r.status()).toBe(200);
 expect(r.headers()['content-type']||'').toMatch(type);
 expect((await r.body()).length).toBeGreaterThan(1000);
});
test('a missing scene file is still 404',async({request})=>{expect((await request.get('/scenes/does-not-exist.webm')).status()).toBe(404)});
