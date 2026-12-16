import {localeHref} from './locale-href';
import {test,expect} from '@playwright/test';

// No two buttons on the matches page may share an accessible name.
//
// The failure this exists for: the shortlist alert's retry and the saved-searches
// alert's retry were both "Retry" in English and both "మళ్లీ ప్రయత్నించండి" in Telugu,
// and both are rendered together when their two reads fail on mount. A page-wide
// getByRole('button',{name:'Try again'}) matched two elements, and a screen reader
// user hears the same name twice with no way to tell which list each one reloads.
// The names now lead with the object they act on (Reload shortlist, Reload saved
// searches), so this test fails when a fifth button arrives sharing a name, rather
// than when somebody cannot tell which retry to press.
//
// Two states are scanned, because the page's controls differ between them:
//   alerts  - search succeeds, both background list reads fail, so both alert retries
//             and the search controls are on screen together.
//   append  - the first page arrives and the next page fails, so the load-more button
//             is in its own error state.
//
// Excluded, deliberately: buttons inside a result card (`.matches-profile-card`).
// Each card carries the same four action names by design, one set per profile, so
// identical names there are the layout working, not an ambiguity. Everything else
// on the page is in scope, including the filters, the quick tools and the saved
// search card.

// The gender and state chips used to share the word "All" with no accessible group name on
// either set (page-client.tsx, the Gender and Place blocks). The groups now carry the names
// already printed above them, so no duplicate is expected here. If one appears, it is new.
const DECLARED_DUPLICATES: Record<string,{count:number,reason:string}> = {};

const row = {tsap_id:'SYN-BUTTON-NAME',full_name:'Fictional Button Name Candidate',age:28,caste:'Reddy',district:'Hyderabad'};
const firstPage = {results:[row],total:30,count:1,offset:0,limit:24,gothram_exclusion:{requested:false,applied:false,reason:''}};

async function openState(page:any, lang:string, state:'alerts'|'append') {
  await page.setViewportSize({width: state==='alerts'?390:1280, height:900});
  await page.addInitScript((l:string)=>localStorage.setItem('tsap_lang',l), lang);
  await page.route('**/api/**', (r:any)=>{
    const url = new URL(r.request().url());
    const path = url.pathname;
    // The session probe is answered inside the catch-all on purpose: Playwright matches
    // the most recently registered route first, so a separate verify route registered
    // before this one would never be reached and the page would render signed out.
    if (path === '/api/auth/verify') return r.fulfill({json:{valid:true,tsap_id:'SYN-BUTTON-NAME-VIEWER'}});
    if (path === '/api/search') {
      const isAppend = Number(url.searchParams.get('offset') || '0') > 0;
      if (state === 'append' && isAppend) return r.fulfill({json:{success:false}});
      return r.fulfill({json:firstPage});
    }
    if (path.startsWith('/api/saved-searches/')) {
      return state === 'alerts'
        ? r.fulfill({status:500, json:{detail:'unavailable'}})
        : r.fulfill({json:{searches:[]}});
    }
    if (path.startsWith('/api/saved/')) {
      return state === 'alerts'
        ? r.fulfill({status:500, json:{detail:'unavailable'}})
        : r.fulfill({json:{saved:[]}});
    }
    return r.fulfill({json:{success:true}});
  });
  await page.goto(localeHref('/matches', lang));
  if (state === 'append') {
    // Ask for the next page the way a member would, so the button enters its error state.
    await page.getByRole('button',{name:/మరిన్ని|Load .* more profiles/}).first().click();
    await expect(page.getByRole('button',{name:lang==='te'?'మరిన్ని ప్రొఫైల్స్ మళ్లీ లోడ్ చేయండి':'Retry loading more',exact:true})).toBeVisible();
  }
}

for (const lang of ['en','te']) {
  for (const state of ['alerts','append'] as const) {
    for (const width of [390,1280]) {
      test(`no duplicate button names ${lang} ${width} ${state}`, async ({page})=>{
        await openState(page, lang, state);
        await page.setViewportSize({width, height:900});
        if (state === 'alerts') {
          // Prove the state this test is about is actually on screen before scanning it,
          // or a page that rendered no alerts would pass by measuring nothing.
          await expect(page.getByRole('button',{name:lang==='te'?'షార్ట్‌లిస్ట్ మళ్లీ లోడ్ చేయండి':'Reload shortlist',exact:true})).toBeVisible();
          await expect(page.getByRole('button',{name:lang==='te'?'Saved searches మళ్లీ లోడ్ చేయండి':'Reload saved searches',exact:true})).toBeVisible();
        }
        // A button's name is what a screen reader announces, and inside a named group it
        // announces the group first. So a control is qualified by the nearest named group
        // it sits in (role=group/region, fieldset legend, or a labelled section), which is
        // why two "All" chips in differently named groups are not duplicates.
        const names:string[] = await page.locator('button:visible').evaluateAll((els:Element[])=>{
          const flat = (s:string|null|undefined)=> (s||'').replace(/\s+/g,' ').trim();
          const groupName = (el:Element)=>{
            const group = el.closest('[role="group"],[role="region"],fieldset,section[aria-label],section[aria-labelledby]');
            if (!group) return '';
            const labelledby = group.getAttribute('aria-labelledby');
            const target = labelledby ? document.getElementById(labelledby.split(' ')[0]) : null;
            return flat(group.getAttribute('aria-label') || target?.textContent || group.querySelector('legend')?.textContent);
          };
          return els
            .filter(e=>!e.closest('.matches-profile-card'))
            .map(e=>{
              const own = flat(e.getAttribute('aria-label') || e.textContent);
              const group = groupName(e);
              return group ? `${group}: ${own}` : own;
            })
            .filter(Boolean);
        });
        expect(names.length, 'the scan found almost no buttons, so it proved nothing').toBeGreaterThan(4);
        if (state === 'alerts') {
          // Tie the scanned set to the state under test: both alert retries must be in it,
          // or this test would pass by scanning a page that never showed them.
          expect(names.some(n=>n.endsWith(lang==='te'?'షార్ట్‌లిస్ట్ మళ్లీ లోడ్ చేయండి':'Reload shortlist'))).toBeTruthy();
          expect(names.some(n=>n.endsWith(lang==='te'?'Saved searches మళ్లీ లోడ్ చేయండి':'Reload saved searches'))).toBeTruthy();
        }
        const counts = new Map<string,number>();
        for (const n of names) counts.set(n, (counts.get(n)||0)+1);
        const duplicates = [...counts].filter(([,n])=>n>1);
        const undeclared = duplicates.filter(([name,count])=>{
          const declared = DECLARED_DUPLICATES[name];
          return !declared || declared.count !== count;
        });
        expect(undeclared, `two buttons share an accessible name:\n  ${undeclared.map(([n,c])=>`${n} ×${c}`).join('\n  ')}\nall names scanned:\n  ${names.join('\n  ')}`).toEqual([]);
      });
    }
  }
}
