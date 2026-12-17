/**
 * Everyday English words that stay English inside Telugu sentences.
 *
 * One definition, two readers: the ratio check in i18n-audit.mjs and the
 * money-surface phrase check in i18n-money-copy.mjs. It lives here rather than
 * in i18n-audit.mjs so the two checks can import it without importing each
 * other (a cycle that deadlocks a top-level await).
 */
export const ALLOWED_ENGLISH = new Set(
  `login log in logout sign signup register registration account profile profiles otp badge badges password
   phone mobile number whatsapp email mail id verified verification verify photo photos selfie app qr code
   link url pdf biodata plan pro free premium credit credits payment pay upi card online offline chat call
   message messages sms admin staff member members user users filter filters search save saved shortlist
   match matches matrimony matrimonial community caste religion dob age height star rasi gothram horoscope
   kundli referral refer invite reward rewards ok yes no new help support contact privacy policy terms
   settings setting dashboard report block unblock follow share download upload edit delete cancel submit
   next back home menu page tab tabs list view views click tap button form data wifi internet google
   facebook instagram youtube telegram gmail mana vivaha manavivaha tsap hd jpg jpeg png webp mb kb now`
    .split(/\s+/)
    .filter(Boolean),
);
