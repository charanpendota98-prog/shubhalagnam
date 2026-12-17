export type BlogSection = {
  heading: string;
  paragraphs: string[];
  tips?: string[];
};

export type BlogArticle = {
  slug: string;
  title: string;
  titleEn: string;
  description: string;
  descriptionEn: string;
  published: string;
  updated: string;
  readMinutes: number;
  keywords: string[];
  intro: string;
  introEn: string;
  sections: BlogSection[];
  sectionsEn: BlogSection[];
};

export const BLOG_ARTICLES: BlogArticle[] = [
  {
    slug: "telugu-matrimony-profile-ela-create-cheyali",
    title: "మంచి మ్యాట్రిమోనీ ప్రొఫైల్ ఎలా తయారు చేయాలి?",
    titleEn: "How to Create a Clear, Helpful Matrimony Profile",
    description: "తెలుగు మ్యాట్రిమోనీ ప్రొఫైల్‌లో ఫోటో, చదువు, ఉద్యోగం, కుటుంబ వివరాలు ఎలా స్పష్టంగా రాయాలో పూర్తి గైడ్.",
    descriptionEn: "A practical guide to profile photos, education, work, family details, privacy settings, and accurately describing verification.",
    published: "2026-09-19",
    updated: "2026-09-19",
    readMinutes: 7,
    keywords: ["Telugu matrimony profile", "మ్యాట్రిమోనీ ప్రొఫైల్", "marriage profile Telugu"],
    intro: "మంచి సంబంధం రావడానికి మొదటి అడుగు నిజమైన, స్పష్టమైన ప్రొఫైల్. ఎక్కువ మాటలు కాకుండా కుటుంబానికి అవసరమైన సమాచారం సరిగ్గా ఇవ్వడం ముఖ్యం.",
    introEn: "A useful profile starts with honest, clear information. Share the details a prospective match and family need; accuracy matters more than lengthy claims.",
    sections: [
      {
        heading: "1. ప్రొఫైల్ ఫోటో ఎలా ఉండాలి?",
        paragraphs: [
          "సహజమైన వెలుతురులో, ముఖం స్పష్టంగా కనిపించే తాజా ఫోటో పెట్టండి. ఎక్కువ ఫిల్టర్లు, సన్‌గ్లాసెస్ లేదా గ్రూప్ ఫోటో వాడకండి.",
          "ఫోటో ప్రైవేట్ ఎంపిక చేసుకుంటే మీ అనుమతి లేకుండా పూర్తి ఫోటో చూపించము.",
        ],
        tips: ["6 నెలల్లో తీసిన ఫోటో", "ముఖం స్పష్టంగా", "సాదా బ్యాక్‌గ్రౌండ్", "కనీసం రెండు ఫోటోలు"],
      },
      {
        heading: "2. చదువు, ఉద్యోగం, ఆదాయం",
        paragraphs: [
          "డిగ్రీ పేరు, ప్రస్తుతం చేసే పని, పని చేసే నగరం స్పష్టంగా రాయండి. ఆదాయ పరిధి ఇవ్వొచ్చు; తప్పు సమాచారం ఇవ్వకండి.",
          "పని చేసే ప్రాంతం సరిగా ఉంటే దగ్గర ప్రాంతాల సంబంధాలు మరింత సరిపోయేలా వస్తాయి.",
        ],
      },
      {
        heading: "3. కుటుంబం మరియు అంచనాలు",
        paragraphs: [
          "కుటుంబ రకం, స్వస్థలం, తల్లిదండ్రుల వివరాలు సంక్షిప్తంగా ఇవ్వండి. భాగస్వామి గురించి తప్పనిసరి విషయాలు మాత్రమే మీ అంచనాల్లో రాయండి.",
          "గౌరవంగా, సానుకూలంగా రాసిన ప్రొఫైల్‌కు స్పందనలు ఎక్కువగా వచ్చే అవకాశం ఉంటుంది.",
        ],
      },
      {
        heading: "4. నమ్మకం పెంచే వెరిఫికేషన్",
        paragraphs: [
          "Phone OTP, selfie/photo రివ్యూ మరియు admin manual ID రివ్యూ వేర్వేరు checks. Government ID రివ్యూ label ఉంటే ఆ document ను team పరిశీలించినట్లు మాత్రమే; ఇది ఇతర profile వివరాలను నిర్ధారించదు. ID number public గా store లేదా display చేయము.",
        ],
      },
    ],
    sectionsEn: [
      {
        heading: "1. Choose a recent, clear profile photo",
        paragraphs: [
          "Use a recent photo taken in natural light, with your face clearly visible. Avoid heavy filters, sunglasses, and group photos.",
          "If you choose photo-private mode, the full photo is not shown without your permission.",
        ],
        tips: ["Taken within the last six months", "Face clearly visible", "Simple background", "At least two photos"],
      },
      {
        heading: "2. Describe education, work, and income accurately",
        paragraphs: [
          "List your degree, current work, and work city clearly. You may provide an income range; do not add information that is not accurate.",
          "A correct work location can make nearby search results more relevant.",
        ],
      },
      {
        heading: "3. Share family details and expectations",
        paragraphs: [
          "Briefly describe your family, hometown, and parents. Include only the expectations that genuinely matter to you in a prospective partner.",
          "A respectful, positive profile may help families understand you; responses are never guaranteed.",
        ],
      },
      {
        heading: "4. Understand what verification means",
        paragraphs: [
          "Phone OTP, selfie or photo review, and manual ID review are separate checks. A Government ID review label means only that the specified document was reviewed; it does not verify other profile details or guarantee identity. The ID number is not displayed publicly.",
        ],
      },
    ],
  },
  {
    slug: "online-matrimony-safety-telugu",
    title: "ఆన్‌లైన్ మ్యాట్రిమోనీలో మోసాల నుంచి ఎలా రక్షించుకోవాలి?",
    titleEn: "How to Stay Safe from Online Matrimony Scams",
    description: "తెలుగు మ్యాట్రిమోనీ మోసం జాగ్రత్తలు: డబ్బు అడిగితే ఏం చేయాలి, గుర్తింపు ఎలా వెరిఫై చేయాలి, సురక్షితంగా ఎలా కలవాలి, ఫిర్యాదు ఎలా చేయాలి.",
    descriptionEn: "Practical safety guidance on money requests, identity checks, first meetings, privacy, and reporting suspicious activity.",
    published: "2026-09-19",
    updated: "2026-09-19",
    readMinutes: 8,
    keywords: ["matrimony fraud Telugu", "online marriage safety", "మ్యాట్రిమోనీ మోసం"],
    intro: "ఆన్‌లైన్ మ్యాట్రిమోనీ ఉపయోగకరమే, కానీ తొందరపడి నమ్మకూడదు. కుటుంబంతో కలిసి వెరిఫై చేసి, పరస్పర సమ్మతి తర్వాతే సంప్రదింపు కొనసాగించండి.",
    introEn: "Online matrimony can help people connect, but take time to verify information. Involve trusted family members if you wish, and continue contact only with mutual consent.",
    sections: [
      {
        heading: "డబ్బు అడిగితే వెంటనే ఆపండి",
        paragraphs: [
          "అత్యవసరం, వీసా, ప్రయాణం, ఆసుపత్రి, బహుమతి లేదా పెట్టుబడి పేరుతో డబ్బు అడగడం పెద్ద హెచ్చరిక. ఒక్క రూపాయి కూడా పంపకుండా ప్రొఫైల్‌ను ఫిర్యాదు చేయండి.",
        ],
        tips: ["UPI ట్రాన్స్‌ఫర్ చేయకండి", "OTP లేదా బ్యాంక్ PIN చెప్పకండి", "స్క్రీన్‌షాట్లు దాచుకోండి", "సహాయ బృందానికి ఫిర్యాదు చేయండి"],
      },
      {
        heading: "గుర్తింపును మూడు దశల్లో వెరిఫై చేయండి",
        paragraphs: [
          "మొదట phone verification badge చూడండి. తర్వాత video call లో మాట్లాడండి. serious stage లో కుటుంబ సభ్యుల సమక్షంలో ID మరియు ఉద్యోగ వివరాలు పరిశీలించండి.",
          "బ్యాడ్జ్ ఒక్కటే పెళ్లికి హామీ కాదు; అది నమ్మకానికి ఒక సంకేతం మాత్రమే.",
        ],
      },
      {
        heading: "మొదటి కలయిక సురక్షితంగా",
        paragraphs: [
          "Public place లో పగటి సమయంలో కలవండి. కుటుంబ సభ్యుడికి location, time చెప్పండి. మీ స్వంత transport వాడండి; private room లేదా దూర ప్రాంతానికి వెళ్లకండి.",
        ],
      },
      {
        heading: "మన వివాహ privacy model",
        paragraphs: [
          "Phone number public profile/search లో ఉండదు. ప్రొఫైల్ యజమాని ఆసక్తి రిక్వెస్ట్ అంగీకరించాక సంప్రదింపు వివరాలు అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో కనిపిస్తాయి; సందేశం చేరుతుందని హామీ లేదు. Profile pages లో అందుబాటులో ఉన్న report/block controls ను ఉపయోగించండి.",
        ],
      },
    ],
    sectionsEn: [
      {
        heading: "Stop if someone asks you for money",
        paragraphs: [
          "Requests for money for an emergency, visa, travel, hospital bill, gift, or investment are serious warning signs. Do not send money; report the profile instead.",
        ],
        tips: ["Do not transfer money by UPI", "Never share an OTP or bank PIN", "Keep relevant screenshots", "Report the profile"],
      },
      {
        heading: "Verify information in more than one way",
        paragraphs: [
          "Review the specific phone-verification status shown on the profile, then consider a video call. If you are both comfortable moving forward, independently check identity and work details through appropriate, consent-based means.",
          "A badge records a particular check; it is not a guarantee of identity, character, or a successful marriage.",
        ],
      },
      {
        heading: "Plan a safer first meeting",
        paragraphs: [
          "Choose a public place and a daytime meeting. Tell someone you trust where you are going and when. Arrange your own transport, and avoid isolated locations or private rooms.",
        ],
      },
      {
        heading: "How Mana Vivaha handles contact details",
        paragraphs: [
          "Phone numbers are not shown on public profiles or search results. After the profile owner accepts an interest request, contact details may appear in the relevant account views. A queued notification does not guarantee delivery. Use report and block controls where available.",
        ],
      },
    ],
  },
  {
    slug: "telugu-pelli-sambandham-checklist",
    title: "తెలుగు పెళ్లి సంబంధం చూసేటప్పుడు కుటుంబం చెక్‌లిస్ట్",
    titleEn: "A Family Checklist for Considering a Marriage Match",
    description: "తెలుగు వివాహ సంబంధం నిర్ణయించే ముందు కుటుంబం మాట్లాడుకోవాల్సిన విలువలు, ఆరోగ్యం, ఉద్యోగం, ఆర్థికం, జాతకం మరియు consent checklist.",
    descriptionEn: "A thoughtful checklist for conversations about consent, values, health, work, finances, family responsibilities, and horoscope traditions.",
    published: "2026-09-19",
    updated: "2026-12-16",
    readMinutes: 9,
    keywords: ["Telugu pelli sambandham", "పెళ్లి చెక్‌లిస్ట్", "Telugu marriage tips"],
    intro: "Profile నచ్చడం ప్రారంభం మాత్రమే. నిర్ణయం ముందు ఇద్దరి అభిప్రాయాలు, కుటుంబ విలువలు, జీవన లక్ష్యాలు ప్రశాంతంగా మాట్లాడుకోవాలి.",
    introEn: "Liking a profile is only a starting point. Before making a decision, take time to discuss each person’s views, family values, and life goals calmly and respectfully.",
    sections: [
      {
        heading: "ఇద్దరి సమ్మతి మొదట",
        paragraphs: ["Bride, groom ఇద్దరికీ స్వతంత్రంగా మాట్లాడే అవకాశం ఇవ్వాలి. కుటుంబ ఒత్తిడి లేకుండా ‘అవును’ లేదా ‘కాదు’ చెప్పే స్వేచ్ఛ ఉండాలి."],
      },
      {
        heading: "జీవన లక్ష్యాలు",
        paragraphs: ["Career కొనసాగించాలా, ఏ నగరంలో ఉండాలి, విదేశీ అవకాశాలు, పిల్లల గురించి అభిప్రాయం వంటి విషయాలు ముందే చర్చించండి."],
        tips: ["Career plans", "Location", "Family responsibilities", "Children", "Lifestyle"],
      },
      {
        heading: "ఆర్థిక స్పష్టత",
        paragraphs: ["జీతం మాత్రమే కాదు; అప్పులు, పొదుపు అలవాట్లు, కుటుంబ బాధ్యతలు కూడా గౌరవంగా మాట్లాడుకోవాలి. కట్నం అడగడం చట్టవిరుద్ధం మరియు అంగీకరించరానిది."],
      },
      {
        heading: "ఆరోగ్యం మరియు జాతకం",
        paragraphs: ["ముఖ్యమైన ఆరోగ్య విషయాలను దాచకుండా పరస్పరం చెప్పుకోవాలి. జాతకం కుటుంబ విశ్వాసానికి ఉపయోగపడొచ్చు, కానీ medical advice లేదా ఇద్దరి consent కి ప్రత్యామ్నాయం కాదు."],
      },
      {
        heading: "Final verification",
        paragraphs: ["చిరునామా, ఉద్యోగం, విద్య మరియు కుటుంబ పరిచయాలను independently verify చేయండి. Government ID రివ్యూ నమోదు చేసిన profile అయితే ఆ నిర్దిష్ట తనిఖీని మాత్రమే గుర్తించండి; అయినా మీ స్వంత due diligence తప్పనిసరి."],
      },
      {
        heading: "మొదటి కాల్: ఏమి మాట్లాడాలి?",
        paragraphs: [
          "రెండు కుటుంబాల మొదటి ఫోన్ కాల్ సాధారణంగా 10-15 నిమిషాలు ఉంటుంది. ఉద్దేశం నిర్ణయం తీసుకోవడం కాదు, ఇరువైపులా ఒకే విషయాలు మాట్లాడుతున్నారా అని తెలుసుకోవడం.",
          "మొదట ఎవరు ఎక్కడ ఉంటున్నారు, కుటుంబ నేపథ్యం, పిల్లల ఉద్యోగం, ఉండాలనుకునే నగరం గురించి మాట్లాడండి. తర్వాత పెళ్లి ఎప్పుడు, ఎక్కడ, ఎంతమంది అనే అంచనాలు మాట్లాడవచ్చు.",
          "ఇద్దరు పిల్లలు ఈ సంబంధం గురించి ఏమనుకుంటున్నారో స్పష్టంగా అడగండి. వాళ్ల అభిప్రాయం లేకుండా ముందుకు వెళ్లడం ఎప్పుడూ మంచిది కాదు.",
        ],
        tips: ["ముందుగా ఒక అజెండా", "అడగడం, వినడం", "పిల్లల అభిప్రాయం మొదట"],
      },
      {
        heading: "సంభాషణలో ఎరుపు జెండాలు",
        paragraphs: [
          "అన్ని ప్రశ్నలకు సమాధానం ఇవ్వకపోవడం, వివరాలు మార్చడం, ఒకటే ప్రశ్నకు రెండు సార్లు వేరే సమాధానం రావడం. ఇవి ఆగి ఆలోచించాల్సిన సంకేతాలు.",
          "అత్యవసరం అని ఒత్తిడి చేయడం, డబ్బు గురించి ముందుగానే అడగడం, ఫోటోలు లేదా పత్రాలు వెంటనే పంపమని బలవంతం చేయడం. సరైన సంబంధంలో ఈ తొందర ఉండదు.",
          "మాట్లాడిన విషయాలు రాసుకోండి. తర్వాత ఇంట్లో అందరికీ ఒకే విషయం చెప్పడం సులభం అవుతుంది.",
        ],
      },
      {
        heading: "The first call: what to cover",
        paragraphs: [
          "The first call between two families usually runs ten to fifteen minutes. The aim is not to decide, but to find out whether both sides are discussing the same things.",
          "Start with where each family lives, the family background, what the candidate does, and the city they expect to settle in. Then the expectations: when a wedding could happen, where, and roughly how many people.",
          "Ask directly what the two people themselves think. Nothing good comes of moving forward without their view on the record.",
        ],
        tips: ["Agree an agenda first", "Ask, then listen", "The two people's view comes first"],
      },
      {
        heading: "Red flags in the conversation",
        paragraphs: [
          "Questions that go unanswered, details that shift, and the same question getting a different answer the second time. Those are reasons to pause rather than push on.",
          "Pressure to decide quickly, money questions before anything else, and demands to send photographs or documents immediately. A serious family does not need to hurry.",
          "Write down what was said. It makes telling the rest of the household the same story much easier.",
        ],
      },
    ],
    sectionsEn: [
      {
        heading: "Start with each person’s consent",
        paragraphs: ["Give both prospective partners a private opportunity to speak. Each person should be free to say yes or no without pressure from family or anyone else."],
      },
      {
        heading: "Discuss life goals",
        paragraphs: ["Talk early about continuing a career, where you may live, possible relocation, and views about children and day-to-day life."],
        tips: ["Career plans", "Location and relocation", "Family responsibilities", "Views about children", "Lifestyle"],
      },
      {
        heading: "Be clear about finances",
        paragraphs: ["Discuss income, debts, savings habits, and family responsibilities respectfully. Dowry demands are illegal in India and should not be accepted."],
      },
      {
        heading: "Health and horoscope traditions",
        paragraphs: ["Share important health information honestly and respectfully. Horoscope matching may matter to a family’s beliefs, but it is not medical advice and cannot replace the consent of both people."],
      },
      {
        heading: "Verify important details independently",
        paragraphs: ["Where appropriate and with consent, check address, work, education, and family references independently. A Government ID review records only that particular document check; your own due diligence is still important."],
      },
    ],
  },
  {
    slug: "telugu-marriage-biodata-ela-rayali",
    title: "తెలుగు వివాహ బయోడేటా ఎలా రాయాలి? వివరాలు, సంప్రదాయం, తప్పులు",
    titleEn: "How to Write a Telugu Marriage Biodata: Details, Traditions, Mistakes",
    description: "తెలుగు వివాహ బయోడేటాలో ఏ వివరాలు రాయాలి, గోత్రం-నక్షత్రం-రాశి వంటివి ఎలా నింపాలి, ఏ తప్పులు చేయకూడదో స్పష్టంగా తెలుసుకోండి.",
    descriptionEn: "What belongs on a Telugu marriage biodata, how to handle gothram, nakshatra and other traditional fields, and the mistakes that cost families time.",
    published: "2026-12-16",
    updated: "2026-12-16",
    readMinutes: 7,
    keywords: ["Telugu marriage biodata", "వివాహ బయోడేటా", "biodata format Telugu", "biodata for marriage"],
    intro: "బయోడేటా అంటే ఒక పేజీలో మీ కుటుంబం ఇంటి పరిచయం. మంచి సంబంధం రావడానికి అందులో ఉన్నది నిజం, స్పష్టం, చదవడానికి సులభం అయితే చాలు. పొడవుగా రాయాల్సిన అవసరం లేదు.",
    introEn: "A biodata is your family's introduction on one page. A good match comes from it being true, clear and easy to read, not long. Most rejections happen over missing or inflated details, not over a short document.",
    sections: [
      {
        heading: "బయోడేటా అంటే ఏమిటి, ఎవరు చదువుతారు?",
        paragraphs: [
          "పెళ్లి సంబంధం చూసేటప్పుడు మొదట ఇచ్చేది బయోడేటా. ఇది ఇద్దరి కుటుంబాలు ఒకరినొకరు అర్థం చేసుకోవడానికి ఇచ్చే సమాచార పత్రం. ఇది ప్రభుత్వ పత్రం కాదు, ఏదీ వెరిఫై చేసిన పత్రం కాదు. మీరు రాసినది మీరే బాధ్యత వహించాలి.",
          "సాధారణంగా తల్లిదండ్రులు, పెద్దలు, కొన్నిసార్లు సంబంధిత యువకులు ఇది చదువుతారు. వాళ్లు వెతికేది మీ గురించి ఒక స్పష్టమైన చిత్రం: చదువు, ఉద్యోగం, కుటుంబం, సంప్రదాయం, ఇంటి ప్రాంతం.",
        ],
      },
      {
        heading: "తప్పనిసరిగా ఉండాల్సిన వివరాలు",
        paragraphs: [
          "పేరు, వయస్సు, ఎత్తు, వైవాహిక స్థితి (ఈ పెళ్లి మొదటి వివాహమా కాదా), చదువు, ఉద్యోగం, పని చేసే నగరం, కుటుంబం (తండ్రి, తల్లి, తోబుట్టువులు), స్వస్థలం, ఇప్పుడు ఉంటున్న ప్రాంతం, సంప్రదింపు వ్యక్తి.",
          "ఆదాయం విషయంలో ఖచ్చితమైన సంఖ్య అవసరం లేదు. సంవత్సరానికి సుమారుగా ఎంత అనే శ్రేణి ఇవ్వడం సరిపోతుంది. ఊహించి పెద్ద సంఖ్య రాయడం తర్వాత ఇబ్బంది కలిగిస్తుంది.",
          "మంచి ఫోటో ఒకటి చాలు: ముఖం స్పష్టంగా కనిపించే, ఇటీవల తీసిన ఫోటో. ఫిల్టర్లు, గ్రూప్ ఫోటోలు అవసరం లేదు.",
        ],
        tips: ["నిజమైన వివరాలే", "ఇటీవలి ఫోటో", "సంప్రదింపు వ్యక్తి పేరు, ఫోన్", "ఒక పేజీలో ఉండాలి"],
      },
      {
        heading: "గోత్రం, నక్షత్రం, రాశి, మాంగ్లిక్: ఏమి రాయాలి?",
        paragraphs: [
          "హిందూ సంప్రదాయంలో గోత్రం, నక్షత్రం, రాశి, మాంగ్లిక్ స్థితి వంటివి బయోడేటాలో కనిపిస్తాయి. ఇవి జాతకానికి సంబంధించిన వివరాలు. మీ కుటుంబం, పురోహితుడు ఏవి అవసరమని చెబుతారో అవి మాత్రమే నింపండి. తెలియని వివరాన్ని ఊహించి రాయకండి; ఖాళీగా ఉంచడం మంచిది.",
          "ముస్లిం కుటుంబాల్లో జమాత్, క్రిస్టియన్ కుటుంబాల్లో డినామినేషన్ వంటి వివరాలు ఉంటాయి. ఏ సమాజమైనా, ఏ వివరం ఎలా రాయాలో ఆ కుటుంబం, సమాజం నిర్ణయిస్తుంది. ఇక్కడ ఏ ఒక్క పద్ధతిని తప్పనిసరి చేయము.",
          "జాతకం చూడాలనుకుంటే, అసలైన జాతక పత్రం ఉంటే దాన్ని విడిగా ఇవ్వండి. ఈ సైట్ జాతకం ఆధారంగా స్కోరు లేదా పెళ్లి తీర్పు తయారు చేయదు.",
        ],
      },
      {
        heading: "ఏ తప్పులు చేయకూడదు?",
        paragraphs: [
          "చదువు, ఉద్యోగం, ఆదాయం పెంచి రాయడం. మొదటి సంభాషణలో ఇది తెలిసిపోతుంది, అప్పుడు నమ్మకం పోతుంది.",
          "పాత ఫోటో, ఇతరుల ఫోటో వాడటం. ఇది తర్వాత పెద్ద సమస్య అవుతుంది.",
          "అవసరం లేని వ్యక్తిగత వివరాలు రాయడం: బ్యాంక్ వివరాలు, ఖచ్చితమైన చిరునామా, యువకుడి/యువతి వ్యక్తిగత ఫోన్ నంబర్. సంప్రదింపు కోసం కుటుంబంలో ఒకరి నంబర్ ఇవ్వడం సురక్షితం.",
        ],
      },
      {
        heading: "ఈ సైట్‌లో బయోడేటా తయారు చేయడం",
        paragraphs: [
          "బయోడేటా స్టూడియోలో వివరాలు నింపి, డిజైన్ ఎంచుకుని, ఒక క్లిక్‌తో హై రెజల్యూషన్ JPG డౌన్‌లోడ్ చేసుకోవచ్చు. ఆ ఫైల్‌ను WhatsApp లో పంపవచ్చు, ప్రింట్ చేయవచ్చు. ఖాతా అవసరం లేదు, ఉచితం.",
          "గుర్తుంచుకోండి: ఆ పత్రంలో ఉండేది మీరు టైప్ చేసినదే. మేము దాన్ని వెరిఫై చేయము. వివరాలు మారితే కొత్తగా తయారు చేసి పంపడం మీ బాధ్యత.",
        ],
        tips: ["ఉచితం", "ఖాతా అవసరం లేదు", "HD JPG డౌన్‌లోడ్", "WhatsApp లో పంపవచ్చు"],
      },
    ],
    sectionsEn: [
      {
        heading: "What a biodata is, and who reads it",
        paragraphs: [
          "A biodata is the first thing families exchange when a marriage proposal begins. It is a one-page summary written so that two families can understand each other. It is not a government document and nothing on it is independently verified; what you write is your responsibility.",
          "Usually parents and elders read it, sometimes the person themselves. What they are looking for is a clear picture: education, work, family, tradition and where the family belongs.",
        ],
      },
      {
        heading: "The details that must be there",
        paragraphs: [
          "Name, age, height, marital status (whether this would be a first marriage), education, work, the city you work in, family (father, mother, siblings), native place, where you live now, and a contact person.",
          "Income does not need an exact figure. A range is enough, and an inflated number becomes a problem the moment the two families talk. One recent photograph where the face is clear is better than several styled ones.",
        ],
        tips: ["Only true details", "A recent photograph", "A named contact person with a phone number", "One page"],
      },
      {
        heading: "Gothram, nakshatra, rasi, manglik: what to fill",
        paragraphs: [
          "Hindu biodatas often carry gothram, nakshatra, rasi and manglik status. These belong to the horoscope side of the match. Fill only what your family and your priest say is expected, and leave a field blank rather than guessing.",
          "Muslim biodatas may carry jamath and Christian biodatas a denomination. Which fields matter, and how they are written, is decided by the family and the community. This site does not impose one format.",
          "If the families want a horoscope match, share the actual jathakam document separately. This site does not compute a star score or issue a marriage verdict.",
        ],
      },
      {
        heading: "The mistakes that cost time",
        paragraphs: [
          "Inflating education, job or income. It surfaces in the first real conversation and the family loses trust.",
          "Using an old photograph or someone else's. It becomes a serious problem later.",
          "Writing details nobody needs: bank information, an exact street address, the candidate's personal phone number. A family contact number is the safer choice.",
        ],
      },
      {
        heading: "Making one on this site",
        paragraphs: [
          "The biodata studio takes the details, offers a design, and downloads a high-resolution JPG in one click. That file can be sent on WhatsApp or printed. No account is needed and it is free.",
          "One thing to be clear about: the document carries what you typed. We do not verify it. If a detail changes, making a new one and sending it is your responsibility.",
        ],
        tips: ["Free", "No account needed", "High-resolution JPG download", "Ready to send on WhatsApp"],
      },
    ],
  },
  {
    slug: "jathakam-antey-emiti",
    title: "జాతకం అంటే ఏమిటి? కుటుంబాలు ఏమి చూస్తాయి",
    titleEn: "What a Jathakam Match Means, and What Families Actually Check",
    description: "జాతకం అంటే ఏమిటి, జాతకం చూసేటప్పుడు కుటుంబాలు ఏమి పరిశీలిస్తాయి, ఈ సైట్ ఏమి చేస్తుంది, ఏమి చేయదు అనేది స్పష్టంగా.",
    descriptionEn: "What a jathakam is, what families look at in a match, and exactly what this site does and does not do with a horoscope document.",
    published: "2026-12-16",
    updated: "2026-12-16",
    readMinutes: 6,
    keywords: ["jathakam match", "జాతకం అంటే ఏమిటి", "horoscope match Telugu"],
    intro: "జాతకం అనేది పుట్టిన తేదీ, సమయం, స్థలం ఆధారంగా తయారయ్యే పత్రం. జాతకం చూడాలా వద్దా అనేది కుటుంబం నిర్ణయం. ఇక్కడ మేము ఏమి చేస్తామో, ఏమి చేయమో స్పష్టంగా చెబుతాము.",
    introEn: "A jathakam is a document built from a birth date, time and place. Whether to check a match against it is a family's decision. This page is about what the document is, what families look at, and what this site does and does not do with it.",
    sections: [
      {
        heading: "జాతకం అంటే ఏమిటి?",
        paragraphs: [
          "పుట్టిన రోజు, సమయం, స్థలం తెలిస్తే పురోహితుడు లేదా జ్యోతిష్యుడు జనన చార్టు తయారు చేస్తారు. అందులో రాశి, నక్షత్రం, లగ్నం వంటి వివరాలు ఉంటాయి. దీన్నే జాతక పత్రం అంటారు.",
          "తెలుగు కుటుంబాల్లో ఇది సాధారణంగా పెళ్లి సంబంధం మొదటి దశలో చర్చకు వస్తుంది. కొన్ని కుటుంబాలు దీన్ని తప్పనిసరి చేస్తాయి, కొన్ని కుటుంబాలు చూడవు. ఇది ప్రాంతం, సమాజం, కుటుంబం మీద ఆధారపడి ఉంటుంది.",
        ],
      },
      {
        heading: "జాతకం చూసేటప్పుడు ఏమి పరిశీలిస్తారు?",
        paragraphs: [
          "సాధారణంగా రాశి, నక్షత్రం, నాడి, గణం వంటి అంశాలను పురోహితుడు పరిశీలిస్తారు. ఏ అంశానికి ఎంత ప్రాధాన్యం ఇవ్వాలి అనేది ప్రతి కుటుంబం, ప్రతి ప్రాంతం తమ పద్ధతిలో నిర్ణయించుకుంటుంది.",
          "అందుకే ఇక్కడ ఏ ఒక్క సూత్రాన్ని నిజమని చెప్పము. మీ కుటుంబం నమ్మే పద్ధతి, మీ పురోహితుడి అభిప్రాయం ఇద్దరికీ తెలియడం ముఖ్యం. ఒక వైపు కుటుంబం మాత్రమే నిర్ణయించడం తర్వాత గొడవలకు దారి తీస్తుంది.",
        ],
      },
      {
        heading: "ఈ సైట్ ఏమి చేస్తుంది, ఏమి చేయదు",
        paragraphs: [
          "మీరు అనుమతి ఉన్న జాతక పత్రాన్ని అప్‌లోడ్ చేసి, దాని రివ్యూ స్థితిని చూడవచ్చు. అంతే.",
          "ఈ సైట్ నక్షత్రాల ఆధారంగా స్కోరు ఇవ్వదు, జాతక చక్రాన్ని తయారు చేయదు, పెళ్లి జరగాలా వద్దా అనే తీర్పు చెప్పదు. అలాంటి తీర్పు ఇవ్వడం మా పని కాదు, అది నిజం కూడా కాదు.",
          "జాతకం చూడాలంటే పురోహితుడిని సంప్రదించండి. ఆయన చెప్పేది కుటుంబాలకు ఒక అభిప్రాయం; అంతిమ నిర్ణయం ఇద్దరి వ్యక్తులదే.",
        ],
        tips: ["స్కోరు ఉండదు", "తయారు చేసిన చక్రం ఉండదు", "పెళ్లి తీర్పు ఉండదు"],
      },
      {
        heading: "జాతకం లేకపోతే?",
        paragraphs: [
          "చాలా కుటుంబాలు జాతకం లేకుండానే ముందుకు వెళ్తాయి. పుట్టిన సమయం తెలియని సందర్భాలు కూడా ఉంటాయి. ఇది ఇద్దరి కుటుంబాల మధ్య నిర్ణయం, ఈ సైట్‌లో ఏదీ తప్పనిసరి కాదు.",
          "జాతకం ఉందా లేదా అనేది మొదటి సంభాషణలోనే స్పష్టంగా చెప్పడం ఇరువైపులా సమయం ఆదా చేస్తుంది.",
        ],
      },
      {
        heading: "జాగ్రత్తలు",
        paragraphs: [
          "జాతక పత్రంలో పుట్టిన తేదీ, సమయం, స్థలం ఉంటాయి. ఇవి వ్యక్తిగత వివరాలు. అవసరమైన కుటుంబానికి మాత్రమే పంపండి.",
          "ఇతరుల జాతక పత్రాన్ని వాళ్ల అనుమతి లేకుండా అప్‌లోడ్ చేయవద్దు. మీ పత్రం మీది, నిర్ణయం కూడా మీదే.",
        ],
      },
    ],
    sectionsEn: [
      {
        heading: "What a jathakam is",
        paragraphs: [
          "From a birth date, time and place, a priest or astrologer prepares a birth chart showing the rasi, nakshatra and lagna. That document is the jathakam.",
          "In Telugu families it usually comes up early in a proposal. Some families treat it as essential, others do not look at it at all. That depends on the region, the community and the family.",
        ],
      },
      {
        heading: "What families look at in a match",
        paragraphs: [
          "A priest typically examines factors such as rasi, nakshatra, nadi and gana. How much weight each one carries is decided by the family and the region, not by a universal rule.",
          "So this site states no formula as fact. What matters is that both families know which tradition they follow and what their priest advises. One side deciding alone usually becomes an argument later.",
        ],
      },
      {
        heading: "What this site does and does not do",
        paragraphs: [
          "You can upload a jathakam document you have permission to share and see its review state. That is the whole feature.",
          "This site does not produce a star score, does not generate a chart, and does not issue a verdict on whether a marriage should happen. That is not our job, and a site cannot honestly make that call.",
          "For an actual match, consult your priest. What he gives you is an opinion your families weigh; the decision belongs to the two people getting married.",
        ],
        tips: ["No score", "No generated chart", "No marriage verdict"],
      },
      {
        heading: "If there is no jathakam",
        paragraphs: [
          "Many families proceed without one, and sometimes the exact birth time is simply not known. That is a decision between the two families; nothing on this site requires a horoscope.",
          "Saying early whether a jathakam exists saves both sides time.",
        ],
      },
      {
        heading: "Handling it safely",
        paragraphs: [
          "A jathakam carries a birth date, time and place. That is personal information; send it only to the family that needs it.",
          "Do not upload someone else's jathakam without their consent. The document is theirs and so is the decision.",
        ],
      },
    ],
  },
  {
    slug: "kutumba-aachaaralu-ela-nirdharinchukovali",
    title: "కుటుంబ ఆచారాలు: ఏమి రాసుకోవాలి, ఇరువైపులా ఏమి నిర్ధారించుకోవాలి",
    titleEn: "Family Customs: What to Write Down, and What to Confirm Together",
    description: "పెళ్లి ఆచారాలు ఇంటికి ఇంటికి మారుతాయి. మీ కుటుంబం ఏమి ఆచరిస్తుందో ఎలా రాసుకోవాలి, ఇరువైపులా ఏమి నిర్ధారించుకోవాలో స్పష్టంగా.",
    descriptionEn: "Wedding customs differ from family to family. How to write down what your family actually follows, and what to confirm with the other family before it becomes a problem.",
    published: "2026-12-16",
    updated: "2026-12-16",
    readMinutes: 6,
    keywords: ["Telugu wedding customs", "పెళ్లి ఆచారాలు", "family customs marriage", "pelli acharalu"],
    intro: "ఒకే జిల్లాలో, ఒకే సమాజంలో కూడా ఇంటికి ఇంటికి ఆచారాలు మారుతాయి. ముందే మాట్లాడుకుంటే పెళ్లి సమయంలో గొడవలు తగ్గుతాయి. ఇక్కడ ఏ ఆచారాన్ని మేము నిర్ణయించము; ఏమి రాసుకోవాలో మాత్రమే చెబుతాము.",
    introEn: "Customs differ from household to household, even inside one district and one community. Talking about them early removes most of the friction later. This page does not prescribe any custom; it is about how to write yours down and what to confirm together.",
    sections: [
      {
        heading: "ముందే మాట్లాడకపోతే ఏమి జరుగుతుంది?",
        paragraphs: [
          "పెళ్లి తేదీ దగ్గరపడ్డాక ఆచారాల గురించి మాట్లాడితే, అప్పటికే ఖర్చులు, ఏర్పాట్లు మొదలై ఉంటాయి. అప్పుడు ఒకరు మార్చుకోవడం కష్టం, గొడవ కూడా అవుతుంది.",
          "ప్రతి కుటుంబం తమ పద్ధతిని సరైనది అనుకుంటుంది. ఎవరూ తప్పు కాదు. రెండు వైపులా ఏమి ఆచరిస్తారో తెలిస్తే, మధ్యలో ఒక మార్గం వెతకడం సులభం అవుతుంది.",
        ],
      },
      {
        heading: "మీ కుటుంబం ఏమి ఆచరిస్తుందో రాసుకోండి",
        paragraphs: [
          "ఏయే కార్యక్రమాలు చేస్తారు (నిశ్చితార్థం, తాంబూలం, పెళ్లి, విందు), ఏ ఆచారం ఎవరు నిర్వహిస్తారు, పురోహితుడు ఎవరు, ఎన్ని రోజులు అనేది మొదట రాసుకోండి.",
          "అలాగే భోజనం, బట్టలు, బహుమతులు, ఇంటికి వచ్చేవాళ్ల సంఖ్య, ఎక్కడ చేయాలనుకుంటున్నారు అనేవి కూడా రాసుకోండి. ఇవే తర్వాత ఎక్కువ చర్చలు వచ్చే విషయాలు.",
          "రాసినది ఎవరూ తప్పు అని చెప్పడం లేదు. ఇది మీ కుటుంబం పద్ధతి, అంతే.",
        ],
        tips: ["కార్యక్రమాల జాబితా", "ఎవరు నిర్వహిస్తారు", "ఖర్చు ఎవరు భరిస్తారు", "ఎక్కడ, ఎప్పుడు"],
      },
      {
        heading: "ఇరువైపులా నిర్ధారించుకోవాల్సినవి",
        paragraphs: [
          "ఏ ఆచారాలు రెండు వైపులా ఒకేలా ఉన్నాయి, ఏవి వేరుగా ఉన్నాయి, ఏవి మార్చుకోలేనివి అని నేరుగా అడగండి. ఊహించకండి.",
          "ఏ కార్యక్రమానికి ఎంత ఖర్చు, ఎవరు భరిస్తారు అనేది ముందే మాట్లాడితే తర్వాత ఇబ్బంది ఉండదు. ఇది డబ్బు గురించి కాదు, స్పష్టత గురించి.",
          "ఇద్దరు పిల్లలు ఏమి కోరుకుంటున్నారో కూడా అడగండి. పెద్దల ఆచారం ముఖ్యం, కానీ ఇద్దరి జీవితం వాళ్లది.",
        ],
      },
      {
        heading: "ఎక్కడ రాసుకోవాలి, ఎలా పంచుకోవాలి",
        paragraphs: [
          "ఒక చిన్న నోట్ లేదా చెక్‌లిస్ట్ సరిపోతుంది. రెండు కుటుంబాలకు ఒకే కాపీ ఉండాలి. ఏదైనా మారితే అందరికీ తెలిసేలా అప్‌డేట్ చేయండి.",
          "మాట్లాడిన ప్రతి విషయం రాయడం వల్ల తర్వాత ఒకరు ఒకలా, మరొకరు ఇంకొకలా గుర్తుంచుకోవడం అనే సమస్య తగ్గుతుంది.",
        ],
      },
      {
        heading: "ఈ సైట్ ఏమి చేస్తుంది, ఏమి చేయదు",
        paragraphs: [
          "మన వివాహ ఏ ఆచారాన్ని తప్పనిసరి చేయదు, ఏ ఆచారాన్ని తప్పు అని చెప్పదు. బయోడేటాలో మీరు రాసిన వివరాలే ఉంటాయి, అంతే.",
          "మీ కుటుంబ ఆచారాలు మీవి. ఇక్కడ ఏదీ వెరిఫై చేయబడదు; నిర్ణయం మీ కుటుంబాలదే.",
        ],
      },
    ],
    sectionsEn: [
      {
        heading: "What happens when nobody talks first",
        paragraphs: [
          "If customs are discussed once the date is close, the money is committed and the arrangements are already moving. Changing course then is hard, and it usually turns into an argument.",
          "Every family believes its own way is the correct one. Nobody is wrong. Knowing what each side actually does makes it possible to find a middle path.",
        ],
      },
      {
        heading: "Write down what your family does",
        paragraphs: [
          "Start with the events you hold (engagement, తాంబూలం, the wedding, the reception), who leads each one, which priest you use, and how many days it runs.",
          "Then the parts that cause the most discussion later: food, clothes, gifts, how many guests come, and where you want it held.",
          "Writing it down does not mean anyone is grading it. It is simply your family's practice.",
        ],
        tips: ["The list of events", "Who leads each one", "Who pays for what", "Where and when"],
      },
      {
        heading: "What to confirm together",
        paragraphs: [
          "Ask directly which customs are the same on both sides, which differ, and which are non-negotiable. Do not assume.",
          "Agree early on what each event costs and who bears it. That conversation is about clarity, not about money.",
          "Ask what the two people themselves want. The elders' customs matter, but the life being built is theirs.",
        ],
      },
      {
        heading: "Where to keep it, and how to share it",
        paragraphs: [
          "A short note or checklist is enough, and both families should hold the same copy. Update it when something changes so nobody is working from an old version.",
          "Writing down what was agreed removes the usual problem: one family remembering it one way and the other remembering it another.",
        ],
      },
      {
        heading: "What this site does, and does not do",
        paragraphs: [
          "Mana Vivaha does not require any custom and does not call any custom wrong. A biodata carries what the family chose to write, nothing more.",
          "Your customs are yours. Nothing here is verified, and the decision belongs to your families.",
        ],
      },
    ],
  },
];

export const articleBySlug = (slug: string) => BLOG_ARTICLES.find((article) => article.slug === slug);
