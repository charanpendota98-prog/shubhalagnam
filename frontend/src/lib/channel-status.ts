import { SITE_CONFIG } from "./site-config";

/**
 * What the site may say about WhatsApp, given whether it has one.
 *
 * The WhatsApp bridge has never been paired, so nothing the site sends over
 * WhatsApp has ever been delivered. The copy still said "alerts are sent over
 * WhatsApp" and the footer advertised "configured WhatsApp" on every page.
 *
 * The fix is a gate rather than a deletion: a sentence appears only when the
 * thing it promises can actually happen. Deleting it would mean that when the
 * bridge is paired the site still says nothing, and someone has to remember to
 * put it back. Gating is honest in both states and needs no future memory.
 *
 * Every string here takes `configured` as an argument, defaulting to the
 * deployment's own setting, so a test can prove both directions without a
 * second build. NEXT_PUBLIC_* is baked at build time and cannot be flipped at
 * runtime, which is exactly why the decision lives in a function.
 */
export function whatsappConfigured(): boolean {
  return Boolean(SITE_CONFIG.supportWhatsapp);
}

/** The footer chip's channel list. Telegram keeps its configured handle; WhatsApp appears only when it exists. */
export function footerChannelLabels(te: boolean, configured: boolean = whatsappConfigured()): string {
  if (configured) return te ? "Telegram, అమల్లో ఉన్న WhatsApp సేవలు" : "Telegram + configured WhatsApp";
  return "Telegram";
}

/** The saved-search note. Unconfigured says what is true now, and nothing about the future. */
export function savedSearchAlertLine(te: boolean, configured: boolean = whatsappConfigured()): string {
  return configured
    ? (te
        ? "సజెషన్‌లు WhatsApp ద్వారా పంపుతాము. అవి చేరుతాయని హామీ ఇవ్వము."
        : "Alerts are sent over WhatsApp, and delivery is not guaranteed.")
    : (te ? "సజెషన్‌లు ఇంకా పంపడం లేదు." : "Alerts are not being sent yet.");
}

/** The terms' description of the service. */
export function termsServicePhrase(te: boolean, configured: boolean = whatsappConfigured()): string {
  // "a profiles + channels service" reads as a plural noun with a singular article, so the phrase
  // is a singular noun phrase: one profile and channel service, not a plural list with "a" in
  // front of it. The same string is used in the Telugu sentence, where it is a quoted English
  // phrase, so both branches change together.
  return configured
    ? (te ? "profile, channel and WhatsApp sharing service" : "profile, channel and WhatsApp sharing service")
    : (te ? "profile and channel service" : "profile and channel service");
}

/** The terms' permission clause: permission to use a channel that exists, not a promise that it does. */
export function termsPromotionPhrase(te: boolean, configured: boolean = whatsappConfigured()): string {
  return configured
    ? (te ? "మా channels/WhatsApp లో" : "our channels/WhatsApp")
    : (te ? "మా channels లో" : "our channels");
}
