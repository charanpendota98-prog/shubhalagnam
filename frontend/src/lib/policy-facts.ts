// No support mailbox is published. manavivaha@gmail.com hard-bounced on
// 20 December 2026 (delivery status failure, recipient does not accept mail), so
// it is not offered anywhere. The owner has not supplied a verified address yet;
// until he does, every surface routes to the in-app Help centre, which creates a
// real ticket. Setting this back to an address requires that address to be added
// to VERIFIED_SUPPORT_ADDRESSES in the same change, and the copy guard fails the
// build otherwise.
export const POLICY_SUPPORT_EMAIL = "";
export const SUPPORT_ROUTE = "/help";
// The public ticket form: the page that raises a ticket with no session, and shows the
// reference on screen. Every surface that names a way to reach a person points here.
export const SUPPORT_TICKET_ROUTE = "/support/new";
export const VERIFIED_SUPPORT_ADDRESSES: string[] = [];
