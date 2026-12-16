import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
const out='artifacts/mv-wedding-tools-review';fs.mkdirSync(out,{recursive:true});
test.use({timezoneId:'Asia/Kolkata'});
for(const lang of ['te','en'])for(const width of [320,390,1280])test(`wedding tools ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:950});await page.emulateMedia({reducedMotion:'reduce'});await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l);window.print=()=>{(window as any).fixturePrints=((window as any).fixturePrints||0)+1}},lang);
 const errors:string[]=[],writes:string[]=[];page.on('pageerror',e=>errors.push(e.message));let astroMode='pending_review';
 await page.route('**/api/**',r=>{const p=new URL(r.request().url()).pathname;
 if(r.request().method()!=='GET'){writes.push(p);return r.fulfill({status:503,json:{success:false,message_en:'Fixture upload not saved',message_telugu:'పరీక్ష upload సేవ్ కాలేదు'}})}
 if(p.startsWith('/api/astro/jathakam/'))return r.fulfill({status:astroMode==='error'?503:200,json:astroMode==='error'?{success:false,message_en:'Fixture state unavailable',message_telugu:'పరీక్ష స్టేటస్ అందుబాటులో లేదు'}:{success:true,tsap_id:'UI_ONLY',state:astroMode,records:astroMode==='pending_review'?[{id:'FICTIONAL-RECORD-ONLY',kind:'pdf',status:'pending',at:'2026-11-17'}]:[]}});
 if(p.startsWith('/api/search/'))return r.fulfill({status:404,json:{message_en:'Fixture profile not found',message_telugu:'పరీక్ష ప్రొఫైల్ దొరకలేదు'}});
 return r.fulfill({json:{success:true,items:[],profiles:[]}})});
 const shot=async(name:string,selector?:string)=>{if(selector)await page.locator(selector).first().scrollIntoViewIfNeeded();else await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await page.evaluate(()=>document.fonts.ready);await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-${name}-after.png`});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy()};
 for(const route of ['biodata','lagna-patrika','muhurtham','pelli-choopulu','porutham']){
  await page.goto(localeHref('/'+route,lang));await expect(page.locator('.mv-wedding-workspace h1:visible')).toHaveCount(1);await expect(page.locator('.mv-wedding-workspace h1:visible')).toBeVisible();await expect(page.locator('.route-context')).toHaveCount(0);await shot(route);await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-${route}-full-after.png`,fullPage:true});
  if(route==='biodata'){
   await page.locator('#biodata-religion').selectOption('Hindu');
   await page.getByRole('button',{name:lang==='te'?'వివరాలను ఎడిట్ చేయండి':'Edit details',exact:true}).click();const name=lang==='te'?'పరీక్ష కోసం మాత్రమే నిజమైన సభ్యుడు కాదు':'FICTIONAL PREVIEW ONLY NOT A REAL MEMBER';await page.getByLabel(lang==='te'?'పూర్తి పేరు':'Full name',{exact:true}).fill(name);await page.getByLabel(lang==='te'?'విద్య':'Education',{exact:true}).fill('Fictional degree');await page.getByRole('button',{name:lang==='te'?'ప్రివ్యూ చూపించండి':'Preview',exact:true}).click();await expect(page.locator('#biodata-canvas h2')).toHaveText(name);await page.locator('#biodata-theme').selectOption('navy');await shot('biodata-filled','#biodata-canvas');await page.locator('#biodata-profile-id').fill('ui_only');await page.getByRole('button',{name:lang==='te'?'వివరాలు నింపండి':'Load details',exact:true}).click();await expect(page.getByRole('status',{name:lang==='te'?'ప్రొఫైల్ వెతుకుడు స్టేటస్':'Profile lookup status'})).toContainText(lang==='te'?'పరీక్ష':'Fixture');await expect(page.locator('#biodata-canvas h2')).toHaveText(name);await shot('biodata-lookup-failed','#biodata-profile-id');await page.locator('#biodata-profile-id').fill('');
   if(width===390){const [d]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:lang==='te'?'HD JPG డౌన్‌లోడ్ చేయండి':'Download HD JPG',exact:true}).click()]);await d.saveAs(`${out}/${lang}-biodata-export.jpg`);}
  }
  if (route === 'lagna-patrika') {
   const brideName = lang === 'te' ? 'పరీక్ష వధువు' : 'FICTIONAL BRIDE';
   const groomName = lang === 'te' ? 'పరీక్ష వరుడు' : 'FICTIONAL GROOM';
   const downloadButton = page.getByRole('button', { name: lang === 'te' ? 'HD కార్డ్ డౌన్‌లోడ్' : 'Download HD card', exact: true });
   const alert = page.locator('.mv-wedding-workspace [role=alert]');
   const expectNoExport = async () => {
    const downloadStarted = page.waitForEvent('download', { timeout: 1500 }).then(() => true, () => false);
    await downloadButton.evaluate((button) => (button as HTMLButtonElement).click());
    expect(await downloadStarted).toBe(false);
    await expect(alert).toHaveText(lang === 'te'
     ? 'కార్డ్ డౌన్‌లోడ్ చేయడానికి ముందు వధువు, వరుడి పేర్లు ఇవ్వండి.'
     : 'Add the bride and groom names before downloading the card.');
   };
   if (width === 390) {
    await expectNoExport();
    await shot('lagna-empty-download-refused', '[role=alert]');
    await page.locator('#patrika-brideName').fill(brideName);
    await expectNoExport();
    await page.locator('#patrika-brideName').fill('');
    await page.locator('#patrika-groomName').fill(groomName);
    await expectNoExport();
   }
   await page.locator('#patrika-brideName').fill(brideName);
   await page.locator('#patrika-groomName').fill(groomName);
   await page.locator('#patrika-venue').fill(lang === 'te' ? 'పరీక్ష వేదిక మాత్రమే' : 'Fictional venue only, not a real booking');
   await page.getByRole('button', { name: lang === 'te' ? '🌿 తిరుమల పట్టు' : '🌿 Emerald Silk', exact: true }).click();
   await expect(page.getByRole('button', { name: lang === 'te' ? '🌿 తిరుమల పట్టు' : '🌿 Emerald Silk', exact: true })).toHaveAttribute('aria-pressed', 'true');
   const share = page.locator('.mv-wedding-workspace a[target=_blank]').first();
   expect(decodeURIComponent(await share.getAttribute('href') || '')).toContain(lang === 'te' ? 'పరీక్ష వధువు' : 'FICTIONAL BRIDE');
   const invitationCard = page.locator('.mv-wedding-workspace article').first();
   await expect(invitationCard).toContainText(brideName);
   await expect(invitationCard).toContainText(groomName);
   expect(await invitationCard.innerText()).not.toMatch(/[🪔👰🤵🗓💍]/u);
   await shot('lagna-filled', 'article');
   if (width === 390) {
    await page.clock.setFixedTime(new Date('2026-12-16T09:02:00.000Z'));
    await page.evaluate(() => {
     const originalFillText = CanvasRenderingContext2D.prototype.fillText;
     (window as unknown as { __exportedCanvasText: string[] }).__exportedCanvasText = [];
     CanvasRenderingContext2D.prototype.fillText = function (text, x, y, maxWidth) {
      (window as unknown as { __exportedCanvasText: string[] }).__exportedCanvasText.push(String(text));
      return originalFillText.call(this, text, x, y, maxWidth);
     };
     const originalClick = HTMLAnchorElement.prototype.click;
     HTMLAnchorElement.prototype.click = function () {
      (window as unknown as { __lastDownloadName?: string }).__lastDownloadName = this.download;
      return originalClick.call(this);
     };
    });
    const [d] = await Promise.all([page.waitForEvent('download'), downloadButton.click()]);
    const requestedFilename = await page.evaluate(() => (window as unknown as { __lastDownloadName?: string }).__lastDownloadName);
    const timestamp = '2026-12-16_143200000';
    const expectedFilename = lang === 'te'
     ? `Lagna_Patrika_${timestamp}_0001.jpg`
     : `Lagna_Patrika_FICTIONAL_GROOM-FICTIONAL_BRIDE_${timestamp}_0001.jpg`;
    expect(requestedFilename).toBe(expectedFilename);
    const exportedText = await page.evaluate(() => (window as unknown as { __exportedCanvasText: string[] }).__exportedCanvasText);
    expect(exportedText.join(' ')).toContain(brideName);
    expect(exportedText.join(' ')).toContain(groomName);
    expect(exportedText.some((text) => /[👰🤵🗓🪔]/u.test(text))).toBe(false);
    if (lang === 'en') expect(d.suggestedFilename()).toBe(expectedFilename);
    expect(await d.failure()).toBeNull();
    await d.saveAs(`${out}/${lang}-patrika-export.jpg`);
    if (lang === 'te') {
     await page.locator('#patrika-brideName').fill('రెండో వధువు');
     await page.locator('#patrika-groomName').fill('రెండో వరుడు');
     const [secondTeluguDownload] = await Promise.all([page.waitForEvent('download'), downloadButton.click()]);
     const secondTeluguFilename = await page.evaluate(() => (window as unknown as { __lastDownloadName?: string }).__lastDownloadName);
     expect(secondTeluguFilename).toBe(`Lagna_Patrika_${timestamp}_0002.jpg`);
     expect(secondTeluguFilename).not.toBe(requestedFilename);
     expect(secondTeluguDownload.suggestedFilename()).toBe(secondTeluguFilename);
     await secondTeluguDownload.saveAs(`${out}/te-patrika-export-second.jpg`);

     await page.locator('#patrika-brideName').fill('మిశ్రమ వధువు ఒకటి');
     await page.locator('#patrika-groomName').fill('Ravi Kumar');
     const [mixedOneDownload] = await Promise.all([page.waitForEvent('download'), downloadButton.click()]);
     const mixedOneFilename = await page.evaluate(() => (window as unknown as { __lastDownloadName?: string }).__lastDownloadName);
     expect(mixedOneFilename).toBe(`Lagna_Patrika_${timestamp}_0003.jpg`);
     expect(mixedOneFilename).not.toContain('Ravi');
     await mixedOneDownload.saveAs(`${out}/te-patrika-mixed-one.jpg`);

     await page.locator('#patrika-brideName').fill('మిశ్రమ వధువు రెండు');
     const [mixedTwoDownload] = await Promise.all([page.waitForEvent('download'), downloadButton.click()]);
     const mixedTwoFilename = await page.evaluate(() => (window as unknown as { __lastDownloadName?: string }).__lastDownloadName);
     expect(mixedTwoFilename).toBe(`Lagna_Patrika_${timestamp}_0004.jpg`);
     expect(mixedTwoFilename).not.toBe(mixedOneFilename);
     expect(mixedTwoDownload.suggestedFilename()).toBe(mixedTwoFilename);
     await mixedTwoDownload.saveAs(`${out}/te-patrika-mixed-two.jpg`);
    } else {
     const [secondEnglishDownload] = await Promise.all([page.waitForEvent('download'), downloadButton.click()]);
     const secondEnglishFilename = await page.evaluate(() => (window as unknown as { __lastDownloadName?: string }).__lastDownloadName);
     expect(secondEnglishFilename).toBe(`Lagna_Patrika_FICTIONAL_GROOM-FICTIONAL_BRIDE_${timestamp}_0002.jpg`);
     expect(secondEnglishFilename).not.toBe(requestedFilename);
     expect(secondEnglishDownload.suggestedFilename()).toBe(secondEnglishFilename);
     await secondEnglishDownload.saveAs(`${out}/en-patrika-export-second.jpg`);
    }
   }
  }
  if(route==='muhurtham'){
   const w=page.locator('.mv-wedding-workspace');const month=w.getByRole('button',{name:lang==='te'?'నవంబర్ 2026 (కార్తీకం)':'Nov 2026',exact:true});await month.click();await expect(month).toHaveAttribute('aria-pressed','true');await expect(w.locator('[data-testid=muhurtham-dates]')).not.toBeEmpty();const search=w.locator('input');await search.fill('ZZZNORESULTFIXTURE');await expect(w.getByRole('status')).toContainText('0');await shot('muhurtham-empty','input');await search.fill('');await expect(w.getByRole('status')).not.toContainText(/^0 /);await w.getByRole('button',{name:lang==='te'?'ముహూర్తాల డాక్యుమెంట్ ప్రింట్ / PDF':'Print / Save PDF',exact:true}).click();expect(await page.evaluate(()=>(window as any).fixturePrints)).toBe(1);await shot('muhurtham-filtered','[data-testid=muhurtham-dates]');if(width<640){const box=await w.locator('[data-testid=muhurtham-dates] button').first().boundingBox();expect(box!.width).toBeGreaterThan(180)}
  }
  if(route==='pelli-choopulu'){
   const customs=page.locator('#pelli-tab-customs');await customs.focus();await page.keyboard.press('ArrowRight');await expect(page.locator('#pelli-tab-parents')).toBeFocused();const checkbox=page.locator('#pelli-check-family');await checkbox.check();await expect(checkbox).toBeChecked();await shot('pelli-checklist','[role=tabpanel]');await page.locator('#pelli-tab-candidates').click();await expect(page.locator('#pelli-panel-candidates')).toBeVisible();await page.locator('#pelli-tab-parents').click();await expect(checkbox).toBeChecked();await page.locator('#pelli-tab-parents').focus();await page.keyboard.press('End');await expect(page.locator('#pelli-tab-dos_donts')).toBeFocused();await shot('pelli-safety','[role=tabpanel]');await page.keyboard.press('Home');await expect(customs).toBeFocused();
  }
  if(route==='porutham'){
   const state=page.getByTestId('jathakam-state');await expect(state).toContainText(lang==='te'?'ఇంకా చెక్ చేయలేదు':'Not checked');const id=page.locator('#jathakam-profile-id');await id.fill('ui_only');await id.blur();await expect(state).toContainText('FICTIONAL-RECORD-ONLY');await shot('porutham-pending','[data-testid=jathakam-state]');astroMode='error';await id.focus();await id.blur();await expect(state).toContainText(lang==='te'?'రివ్యూ స్టేటస్ అందుబాటులో లేదు':'Review state unavailable');await expect(state).not.toContainText('FICTIONAL-RECORD-ONLY');await shot('porutham-failed','[data-testid=jathakam-state]');astroMode='unexpected_future_value';await id.focus();await id.blur();await expect(state).toContainText(lang==='te'?'గుర్తించలేకపోయాం':'not recognised');astroMode='unavailable';await id.focus();await id.blur();await expect(state).toContainText(lang==='te'?'సమర్పించలేదు':'Not submitted');await shot('porutham-not-submitted','[data-testid=jathakam-state]');
   await page.locator('#jathakam-file').setInputFiles({name:'fixture-only.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\nFixture only, not a horoscope')});await page.getByRole('button',{name:lang==='te'?'రివ్యూ కోసం అప్‌లోడ్ చేయండి':'Upload for review',exact:true}).click();await expect(page.locator('.mv-wedding-workspace [role=alert]')).toContainText(lang==='te'?'పరీక్ష':'Fixture');expect(await page.locator('#jathakam-file').inputValue()).toContain('fixture-only.pdf');await shot('porutham-upload-failed','[role=alert]');
  }
 }
 expect(errors).toEqual([]);expect(writes).toEqual(['/api/astro/jathakam/upload']);
});
