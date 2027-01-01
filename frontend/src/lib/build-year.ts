/**
 * The year the site was built, for anything rendered into the served bytes.
 *
 * WHY THIS EXISTS. The footer used to read the clock during render
 * (`new Date().getFullYear()`), in a "use client" component that is also
 * server-rendered. That is the same value on the day of the build and a different
 * value on any client after 31 December, so on 1 January 2027 every page on the
 * site threw React error #418 - "text content does not match the server-rendered
 * HTML" - and the served bytes carried the previous year for the whole year
 * afterwards.
 *
 * This constant is evaluated on the server: at build time for a prerendered page,
 * at server start for one rendered per request. It is passed down to the client as
 * a prop so the first client render agrees with the HTML, and the component
 * corrects itself in an effect when the client's year has moved on.
 *
 * Import it only from server components. Importing it into a "use client" file
 * would evaluate it in the browser and put the mismatch straight back.
 */
export const BUILD_YEAR = new Date().getFullYear();
