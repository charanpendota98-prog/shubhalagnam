// Step 11b-4: member-to-friend share copy.
// No rupee amounts or reward figures in any text a member sends or displays
// to a friend; amounts live only in the member-facing programme terms.

export const SHARE_TERMS_NOTE_TE = "బహుమతి అర్హత మరియు మినహాయింపులు";
export const SHARE_TERMS_NOTE_EN = "Reward eligibility and exclusions";

export function fallbackShareMessages(te, link, rulesLink) {
  return te
    ? [
        `🙏 మన వివాహ (Mana Vivaha)\nఉచిత రిజిస్ట్రేషన్ • 3 ఆసక్తి రిక్వెస్ట్‌లు\nనా referral link: ${link}\nనిబంధనలు: ${rulesLink}`,
        `మన వివాహలో రిజిస్టర్ చేసుకోండి: ${link}\nచెల్లుబాటు అయ్యే referral ద్వారా కొత్త సభ్యుడికి +1, పరిచయం చేసిన సభ్యుడికి +2 ఆసక్తి రిక్వెస్ట్ క్రెడిట్‌లు లభిస్తాయి; ఇవి నగదు కాదు.\nనిబంధనలు: ${rulesLink}`,
        `బహుమతి ఏదైనా మొదటి అర్హత కలిగిన వినియోగదారు ప్లాన్ చెల్లింపుపై ఒక్కసారి మాత్రమే లభించవచ్చు. మినహాయింపులు, అర్హత మరియు మాన్యువల్ రివ్యూ వర్తిస్తాయి: ${rulesLink}`,
      ]
    : [
        `🙏 Mana Vivaha (మన వివాహ)\nFree registration • 3 interest requests\nMy referral link: ${link}\nTerms: ${rulesLink}`,
        `Join Mana Vivaha: ${link}\nA valid referral grants +1 interest-request credit to the new member and +2 to the referrer; these credits are not cash.\nTerms: ${rulesLink}`,
        `A one-time reward may apply to the first qualifying consumer-plan payment only. Exclusions, eligibility checks, and manual review apply: ${rulesLink}`,
      ];
}

export function posterShareText(te, refRegistrationUrl) {
  return te
    ? `🙏 మన వివాహ (Mana Vivaha)\nఉచిత రిజిస్ట్రేషన్ • 3 ఆసక్తి రిక్వెస్ట్‌లు.\nనా referral link: ${refRegistrationUrl}\n${SHARE_TERMS_NOTE_TE}: https://manavivaha.in/referral`
    : `🙏 Mana Vivaha (మన వివాహ)\nFree registration • 3 interest requests.\nMy referral link: ${refRegistrationUrl}\n${SHARE_TERMS_NOTE_EN}: https://manavivaha.in/referral`;
}

// Partner register page WhatsApp share: no amounts, plan codes or credit figures.
export function partnerShareText(te, link) {
  return te
    ? `Mana Vivaha • మన వివాహ లో రిజిస్టర్ చేసుకోండి. ఉచిత రిజిస్ట్రేషన్. Referral credits మరియు ఏదైనా బహుమతికి అర్హత నియమాలు వర్తిస్తాయి. నియమాలు: https://manavivaha.in/referral ${link}`
    : `Register on Mana Vivaha • మన వివాహ. Free registration. Referral credits and any reward follow eligibility rules; exclusions apply. Terms: https://manavivaha.in/referral ${link}`;
}
