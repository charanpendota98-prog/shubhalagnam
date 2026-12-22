export type SupportTicket = {
  ticket_id: string;
  tsap_id: string;
  subject: string;
  status: string;
  category: string;
  messages: { sender: string; text: string }[];
  /** "member" for an account ticket, "public" for one raised with no login. */
  source?: string;
  /** The reply route a public complaint gave, and what kind it is. */
  contact?: string;
  contact_kind?: string;
  reachable?: boolean;
  created_at?: string;
  /** The site's published clocks, stamped when the ticket was created. */
  ack_due_at?: string;
  resolve_due_at?: string;
};

export function supportTicketsFrom(value: unknown): SupportTicket[] | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const data = value as Record<string, unknown>;
  if (data.success === false || !Array.isArray(data.tickets)) return null;
  const valid = data.tickets.every((ticket: unknown) => {
    if (!ticket || typeof ticket !== "object" || Array.isArray(ticket)) return false;
    const row = ticket as Record<string, unknown>;
    return ["ticket_id", "tsap_id", "subject", "status", "category"].every(key => typeof row[key] === "string") &&
      Array.isArray(row.messages) && row.messages.every((message: unknown) => {
        if (!message || typeof message !== "object" || Array.isArray(message)) return false;
        const item = message as Record<string, unknown>;
        return typeof item.sender === "string" && typeof item.text === "string";
      });
  });
  return valid ? data.tickets as SupportTicket[] : null;
}

/**
 * A public complaint is an ordinary ticket with no member behind it. Staff need to
 * see that at a glance, and to see how old it is against the clocks the site
 * publishes (24 hours to acknowledge, 7 days to resolve) rather than working it out
 * from a timestamp in their head.
 */
export function isPublicComplaint(ticket: SupportTicket): boolean {
  return ticket.source === "public" || (!ticket.tsap_id && ticket.ticket_id.startsWith("CMP-"));
}

export function ticketAgeHours(createdAt: string | undefined, now: number = Date.now()): number | null {
  if (!createdAt) return null;
  const started = Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(createdAt) ? createdAt : `${createdAt}Z`);
  if (!Number.isFinite(started)) return null;
  return Math.max(0, Math.round(((now - started) / 3600000) * 10) / 10);
}

/** True only while the ticket is still open and the acknowledgement clock has run out. */
export function ticketAckOverdue(ticket: SupportTicket, now: number = Date.now()): boolean {
  if (ticket.status !== "open") return false;
  const dueAt = ticket.ack_due_at || "";
  const due = Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(dueAt) ? dueAt : `${dueAt}Z`);
  return Number.isFinite(due) && now > due;
}
