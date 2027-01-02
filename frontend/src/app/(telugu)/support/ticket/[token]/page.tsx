import PublicTicketPage from "./page-client";

/**
 * A ticket lives behind a bearer token in the path. It must never be indexed, and the referrer
 * must never carry the token onward, so both are refused at the page level as well as in the API
 * response headers.
 */
export const metadata = {
  title: "Your ticket · Mana Vivaha",
  robots: { index: false, follow: false, nocache: true },
};

export default PublicTicketPage;
