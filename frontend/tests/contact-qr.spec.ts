import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
const TOKEN='FIXTURE_opaque_token_0123456789abcdef';
for(const width of [390,1280])test(`contact QR dialog issues a token for the verified owner and shows no number ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));
 const posts:{path:string,body:any}[]=[];
 await page.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;
  if(path==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'COOKIE_OWNER'}});
  if(path.startsWith('/api/search/'))return r.fulfill({json:{profile:{tsap_id:path.split('/').pop(),full_name:'Fictional member',age:29,gender:'Bride'},quality:{}}});
  if(path.startsWith('/api/saved/'))return r.fulfill({json:{saved:[]}});
  if(path==='/api/unlock'){posts.push({path,body:r.request().postDataJSON()});return r.fulfill({json:{success:true,phone_masked:'91••••••99'}})}
  if(path==='/api/contact/token'){posts.push({path,body:r.request().postDataJSON()});return r.fulfill({json:{ok:true,token:TOKEN,expires_in:300}})}
  return r.fulfill({json:{success:true,rows:[],total:0,items:[]}})});
 await page.goto('/en/search/FICTIONAL');
 await page.getByRole('button',{name:'📞 Contact after acceptance',exact:true}).click();
 await page.getByRole('button',{name:'📇 View contact QR',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Contact QR'});await expect(dialog).toBeVisible();await expect(dialog.locator('svg').first()).toBeVisible();
 expect(posts.filter(x=>x.path==='/api/contact/token').length).toBe(1);
 const tokenPost=posts.find(x=>x.path==='/api/contact/token')!;expect(tokenPost.body.viewer_id).toBe('COOKIE_OWNER');expect(tokenPost.body.target_id).toBe('FICTIONAL');
 await expect(page.getByText(/\d{10}/)).toHaveCount(0);await expect(dialog).not.toContainText(TOKEN);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
});
for(const lang of ['en','te'])test(`contact resolve page redeems the fragment token once and shows no number ${lang}`,async({page})=>{
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const urls:string[]=[];const bodies:string[]=[];
 await page.route('**/api/**',r=>{const u=new URL(r.request().url());if(u.pathname==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'COOKIE_OWNER'}});
  if(u.pathname==='/api/contact/resolve'&&r.request().method()==='POST'){urls.push(r.request().url());bodies.push(r.request().postData()||'');return r.fulfill({json:{ok:true,wa_link:'https://wa.me/919000000099',phone_masked:'91••••••99'}})}
  return r.fulfill({json:{success:true}})});
 await page.goto(localeHref('/contact/resolve#t='+TOKEN,lang));
 const wa=page.getByRole('link',{name:lang==='en'?/Open WhatsApp/:/WhatsApp/});await expect(wa).toBeVisible();await expect(wa).toHaveAttribute('href','https://wa.me/919000000099');
 await expect(page.getByText('91••••••99')).toBeVisible();await expect(page.getByText('9000000099')).toHaveCount(0);
 expect(urls.length).toBe(1);expect(urls[0]).not.toContain(TOKEN);expect(new URL(urls[0]).pathname).toBe('/api/contact/resolve');expect(new URL(urls[0]).search).toBe('');expect(JSON.parse(bodies[0]).token).toBe(TOKEN);
 expect(page.url()).not.toContain(TOKEN);
 const sameUrl=page.url();await page.evaluate(()=>{(window as any).__sameContactDocument=true});await page.getByRole('button',{name:lang==='en'?'తెలుగులో చూపించండి':'Show in English',exact:true}).click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='en'?'te-IN':'en-IN');/* The switch navigates now, so the document is a new one and the address moves to the
   twin route. What this test protects is the token: the fragment is stripped on mount,
   so a navigation cannot redeem it again. Assert the property, not the mechanism. */
expect(urls).toHaveLength(1);await expect(page.getByText('91••••••99')).toBeVisible();
});
test('contact resolve page with an invalid token shows a refusal and no link',async({page})=>{
 await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));
 await page.route('**/api/**',r=>{const u=new URL(r.request().url());if(u.pathname==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'COOKIE_OWNER'}});
  if(u.pathname==='/api/contact/resolve')return r.fulfill({status:410,json:{detail:{reason:'already_used',en:'This contact QR was already used. Create a fresh one from the profile.',te:'ఈ సంప్రదింపు QR ఇప్పటికే వాడబడింది.'}}});
  return r.fulfill({json:{success:true}})});
 await page.goto('/en/contact/resolve#t=USED_TOKEN');
 await expect(page.getByText(/already used|no longer valid/i).first()).toBeVisible();await expect(page.getByRole('link',{name:/WhatsApp/})).toHaveCount(0);
 await page.goto('/en/contact/resolve');await page.reload();await expect(page.getByText(/incomplete/i)).toBeVisible();
});
