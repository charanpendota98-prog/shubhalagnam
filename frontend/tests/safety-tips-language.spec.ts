import {test,expect} from '@playwright/test';
import {localeHref} from './locale-href';

/**
 * THE ENGLISH SAFETY PAGE MUST BE READABLE IN ENGLISH.
 *
 * Measured on the live build 3ae71bc7: /en/safety translated the hero and the section
 * heading and then rendered all six tip cards in Telugu, titles and bodies, under a
 * heading that said so out loud ("read in Telugu - 2 minutes"). An English-only member
 * opening the English safety page could not read the safety advice.
 *
 * The API carried English for every tip the whole time (title_en, en); the page simply
 * never used it. So this asserts the rendered page, not the payload: on /en, no card in
 * the tips grid may contain a character in the Telugu block, and no card may be empty.
 * The Telugu page is asserted too, in the same shape, so the test proves the two locales
 * are actually distinguished rather than that the page is quiet in both.
 *
 * The payload below is the one the backend serves (backend/safety.py). The backend has
 * its own guard (backend/test_safety_tips_copy.py) so a tip added without English copy
 * fails there rather than here.
 */

const TIPS = [
  {
    "icon": "💰",
    "title": "అత్యవసర డబ్బు రిక్వెస్ట్‌లపై జాగ్రత్త",
    "title_en": "Be careful with urgent requests for money",
    "telugu": "Registration fee / visa / hospital / train ticket అంటూ వెంటనే డబ్బు అడిగితే, చెల్లించే ముందు కుటుంబంతో స్వతంత్రంగా నిర్ధారించండి. అనుమానం ఉంటే report చేయండి; రివ్యూ సమయం, ఫలితం మారవచ్చు.",
    "en": "If someone asks you for money straight away, for a registration fee, a visa, a hospital bill or a train ticket, check with your family independently before you pay. If something feels wrong, report it; review time and the outcome can vary."
  },
  {
    "icon": "📸",
    "title": "ఫోటోను స్వతంత్రంగా నిర్ధారించండి",
    "title_en": "Check profile photos independently",
    "telugu": "మ్యాట్రిమోనీ ప్రొఫైల్‌లో ఉన్న ఫోటో వేరే వాళ్లది కూడా అయి ఉండవచ్చు. WhatsApp వీడియో కాల్ (2 నిమిషాలు) చేసి ఆ వ్యక్తి గుర్తింపును మీరే నిర్ధారించుకోండి.",
    "en": "The photo on a profile may belong to someone else. Do a WhatsApp video call, two minutes is enough, and check the person's identity yourself. A photo review is not an identity check."
  },
  {
    "icon": "🏠",
    "title": "మొదటి పరిచయానికి బహిరంగ ప్రదేశాన్ని ఎంచుకోండి",
    "title_en": "Meet in a public place",
    "telugu": "మొదటి పరిచయం పెళ్లి చూపులకో, గుడికో, హోటల్ లాబీకో వెళ్లండి — ఇంట్లో కాదు, ఒంటరిగా కాదు. ఇంట్లో పెద్దలను లేదా నమ్మకమైన వ్యక్తిని తీసుకెళ్లండి.",
    "en": "For a first meeting go to a bride-viewing, a temple or a hotel lobby, not to a house, and not alone. Take the elders in your family, or someone you trust, with you."
  },
  {
    "icon": "📱",
    "title": "నంబర్ లేదా OTP ను ఎవరికీ ఇవ్వవద్దు",
    "title_en": "Never share a one-time code",
    "telugu": "మన సైట్‌లో నంబర్, ప్రొఫైల్ యజమాని ఆసక్తి అంగీకరించిన తర్వాత మాత్రమే పంచుకుంటారు. OTP అని ఎవరు అడిగినా ఇవ్వకండి.",
    "en": "On this site a phone number is shared only after the profile owner accepts an interest. Never give a one-time code to anyone who asks for it."
  },
  {
    "icon": "📄",
    "title": "పత్రాలను కుటుంబంతో కలిసి పరిశీలించండి",
    "title_en": "Look at important documents with family",
    "telugu": "వయస్సు, ID, చదువు పత్రాల అసలు కాపీలు చూసి, పెద్దలతో కలిసి మాత్రమే నిర్ణయం తీసుకోండి.",
    "en": "See the original copies of age, ID and education documents, and take the decision together with the elders."
  },
  {
    "icon": "🚫",
    "title": "సభ్యుల మధ్య చాట్ లేదు — జాగ్రత్తగా సంప్రదించండి",
    "title_en": "No chat between members",
    "telugu": "సభ్యుల మధ్య చాట్ లేదు. ఆసక్తి అంగీకరించిన తర్వాత మీరు నేరుగా మాట్లాడుకోవచ్చు (మేము మధ్యలో ఉండం). సహాయం కోసం ఒక chat ఉంది; అది అధికారిక సమాచారం నుంచి మాత్రమే సమాధానం ఇస్తుంది, మరొక సభ్యుడికి సందేశం పంపదు.",
    "en": "There is no chat between members. After an interest is accepted you talk to each other directly, and we are not in the middle. The site does have a help chat: it answers from approved information and cannot message another member."
  }
];

const TELUGU_SCRIPT = /[\u0C00-\u0C7F]/;

for (const lang of ['te','en'] as const) for (const width of [390,1280]) test(`safety tips render in the page's own language ${lang} ${width}`, async ({page}) => {
  await page.setViewportSize({width,height:900});
  await page.route('**/api/**',r=>{
    const p=new URL(r.request().url()).pathname;
    if(p==='/api/safety/tips')return r.fulfill({json:{tips:TIPS,report_categories:[],verify_levels:[],message_telugu:''}});
    return r.fulfill({json:{success:true,valid:false,items:[],blocked:[],reports:[],appeals:[]}});
  });
  await page.goto(localeHref('/safety',lang),{waitUntil:'domcontentloaded'});

  const cards=page.locator('[data-testid="safety-tips"] > div');
  await expect(cards).toHaveCount(TIPS.length,{timeout:20000});
  const texts=(await cards.allInnerTexts()).map(t=>t.replace(/\s+/g,' ').trim());
  // Printed so the gate log carries what was actually on the page, per card, per width.
  console.log(`MEASURED safety tips ${lang} ${width}: ${JSON.stringify(texts)}`);

  for(const [i,text] of texts.entries()){
    expect(text.length,`card ${i + 1} on ${lang} ${width} is empty`).toBeGreaterThan(20);
    if(lang==='en')expect(TELUGU_SCRIPT.test(text),`card ${i + 1} on the English page is not in English: ${text}`).toBe(false);
    else expect(TELUGU_SCRIPT.test(text),`card ${i + 1} on the Telugu page is not in Telugu: ${text}`).toBe(true);
  }

  // The heading no longer tells an English reader to go and read Telugu.
  if(lang==='en')await expect(page.locator('main')).not.toContainText('read in Telugu');
  else await expect(page.locator('main')).toContainText('భద్రతా సూచనలు');
});
