export type SupportTicket = {
  ticket_id: string;
  tsap_id: string;
  subject: string;
  status: string;
  category: string;
  messages: { sender: string; text: string }[];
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

export type ChatTicket = {
  id: string;
  at: string;
  topic: string;
  status: string;
  note: string;
  replies: { at: string; text: string }[];
};

/**
 * A member's own help-chat tickets, in exactly the field set the route promises.
 *
 * Validated field by field rather than cast: this payload is rendered straight into the account
 * page, so a shape change upstream has to show as "could not load" rather than as a blank panel
 * that reads like "no tickets".
 */
export function chatTicketsFrom(value: unknown): ChatTicket[] | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const data = value as Record<string, unknown>;
  if (data.success !== true || !Array.isArray(data.tickets)) return null;
  const valid = data.tickets.every((ticket: unknown) => {
    if (!ticket || typeof ticket !== "object" || Array.isArray(ticket)) return false;
    const row = ticket as Record<string, unknown>;
    if (!["id", "at", "topic", "status", "note"].every(key => typeof row[key] === "string")) return false;
    if (!Array.isArray(row.replies)) return false;
    return row.replies.every((reply: unknown) => {
      if (!reply || typeof reply !== "object" || Array.isArray(reply)) return false;
      const item = reply as Record<string, unknown>;
      return typeof item.at === "string" && typeof item.text === "string";
    });
  });
  return valid ? (data.tickets as ChatTicket[]) : null;
}
