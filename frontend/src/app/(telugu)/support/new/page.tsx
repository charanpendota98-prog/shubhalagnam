import NewPublicTicket from "./page-client";

/**
 * A ticket form for people who are not signed in, so it must never be indexed: the page is a way
 * into a support thread, not a destination.
 */
export const metadata = {
  title: "Need a person? · Mana Vivaha",
  robots: { index: false, follow: false },
};

export default NewPublicTicket;
