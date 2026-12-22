import test from "node:test";
import assert from "node:assert/strict";

import {
  MAX_MESSAGE,
  MAX_SUBJECT,
  buildComplaintBody,
  complaintMessage,
  complaintReference,
} from "../src/lib/public-complaint.ts";
import {
  isPublicComplaint,
  supportTicketsFrom,
  ticketAckOverdue,
  ticketAgeHours,
} from "../src/lib/support-tickets.ts";

const draft = {
  category: "account_access",
  subject: "Cannot log in",
  message: "My account says it is blocked and I cannot sign in.",
  contact: "person@example.com",
  profileReference: "",
  website: "",
};

test("a complaint is sent trimmed, with the honeypot untouched for the server to judge", () => {
  const built = buildComplaintBody({ ...draft, subject: "  Cannot log in  ", message: "  blocked account, no way in  " });
  assert.equal(built.ok, true);
  assert.equal(built.body.subject, "Cannot log in");
  assert.equal(built.body.message, "blocked account, no way in");
  assert.equal(built.body.website, "");
  assert.equal(built.body.category, "account_access");
});

test("an empty or stub complaint is refused before a round trip", () => {
  assert.equal(buildComplaintBody({ ...draft, subject: "hi" }).error, "subject");
  assert.equal(buildComplaintBody({ ...draft, message: "help" }).error, "message");
  assert.equal(buildComplaintBody({ ...draft, subject: "", message: "" }).ok, false);
});

test("over-long text is cut to the length the server accepts", () => {
  const built = buildComplaintBody({ ...draft, subject: "s".repeat(MAX_SUBJECT + 50), message: "m".repeat(MAX_MESSAGE + 50) });
  assert.equal(built.body.subject.length, MAX_SUBJECT);
  assert.equal(built.body.message.length, MAX_MESSAGE);
});

test("a success body without a reference is not a success", () => {
  assert.equal(complaintReference({ success: true }), "");
  assert.equal(complaintReference({ success: false, reference: "CMP-261222-AB12CD" }), "");
  assert.equal(complaintReference({ success: true, reference: "n/a" }), "");
  assert.equal(complaintReference({ success: true, reference: "CMP-261222-AB12CD" }), "CMP-261222-AB12CD");
  assert.equal(complaintReference(null), "");
});

test("the sentence the server wrote is shown in the reader's language", () => {
  const body = { message: { en: "Recorded, keep it.", te: "నమోదైంది, భద్రంగా ఉంచుకోండి." } };
  assert.equal(complaintMessage(body, true), "నమోదైంది, భద్రంగా ఉంచుకోండి.");
  assert.equal(complaintMessage(body, false), "Recorded, keep it.");
  assert.equal(complaintMessage({}, true), "");
});

const publicTicket = {
  ticket_id: "CMP-261222-AB12CD",
  tsap_id: "",
  subject: "Cannot log in",
  status: "open",
  category: "account_access",
  source: "public",
  contact: "person@example.com",
  contact_kind: "email",
  created_at: "2026-12-22T16:00:00",
  ack_due_at: "2026-12-23T16:00:00",
  resolve_due_at: "2026-12-29T16:00:00",
  messages: [{ sender: "public", text: "My account says it is blocked." }],
};

test("a public complaint passes the queue's validator and is labelled as one", () => {
  const rows = supportTicketsFrom({ success: true, tickets: [publicTicket] });
  assert.ok(rows && rows.length === 1);
  assert.equal(isPublicComplaint(rows[0]), true);
  assert.equal(rows[0].contact, "person@example.com");
});

test("a member ticket is not labelled a public complaint", () => {
  const member = { ...publicTicket, ticket_id: "TKT-261222-0001", tsap_id: "PH2M01", source: "member" };
  assert.equal(isPublicComplaint(member), false);
});

test("age is measured from the stored clock, and an unreadable one is not zero", () => {
  const now = Date.parse("2026-12-23T04:00:00Z");
  assert.equal(ticketAgeHours("2026-12-22T16:00:00", now), 12);
  assert.equal(ticketAgeHours("", now), null);
  assert.equal(ticketAgeHours("not a date", now), null);
});

test("only an open ticket past its acknowledgement clock is overdue", () => {
  const before = Date.parse("2026-12-23T15:00:00Z");
  const after = Date.parse("2026-12-23T17:00:00Z");
  assert.equal(ticketAckOverdue(publicTicket, before), false);
  assert.equal(ticketAckOverdue(publicTicket, after), true);
  assert.equal(ticketAckOverdue({ ...publicTicket, status: "answered" }, after), false);
});
