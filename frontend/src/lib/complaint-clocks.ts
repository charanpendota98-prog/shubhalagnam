/**
 * The one complaint clock the site promises, in every locale and on every page.
 *
 * Before this file there were four: /contact said 24 hours and 7 days, /terms
 * section 11 said 48 hours and 15 days, /privacy said 15 days with a 48-hour
 * acknowledgement, and /terms disputes said 30 days. Four promises on one site
 * read as nobody owning the policy.
 *
 * The clock kept is the Consumer Protection (E-Commerce) Rules 2020 one - 48
 * hours to acknowledge, one month to redress - because that is the clock the
 * site is held to, and a promise it can keep is worth more than a faster one it
 * cannot. backend/ecosystem3.py stamps the same numbers on a complaint record;
 * backend/tests/test_public_complaint.py fails if the two ever disagree.
 */
export const COMPLAINT_ACK_HOURS = 48;
export const COMPLAINT_REDRESS_DAYS = 30;

/** The sentence every page prints, so a change happens in one place. */
export function complaintClock(te: boolean): string {
  return te
    ? `ఫిర్యాదు అందినట్టు ${COMPLAINT_ACK_HOURS} గంటల్లో తెలియజేస్తాం, ${COMPLAINT_REDRESS_DAYS} రోజుల్లో పరిష్కరించడానికి ప్రయత్నిస్తాం.`
    : `We acknowledge a complaint within ${COMPLAINT_ACK_HOURS} hours and try to resolve it within ${COMPLAINT_REDRESS_DAYS} days.`;
}
