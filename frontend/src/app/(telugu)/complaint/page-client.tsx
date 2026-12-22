"use client";

import { useEffect, useRef, useState } from "react";

import Link from "@/components/LocaleLink";
import { apiDisplayMessage, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import {
  COMPLAINT_CATEGORIES,
  EMPTY_DRAFT,
  MAX_CONTACT,
  MAX_MESSAGE,
  MAX_PROFILE_REFERENCE,
  MAX_SUBJECT,
  buildComplaintBody,
  complaintMessage,
  complaintReference,
  type ComplaintCategory,
  type ComplaintDraft,
} from "@/lib/public-complaint";

/**
 * /complaint — a complaints route that does not need an account.
 *
 * Every other support surface on this site needs a session: the member ticket
 * form, the account page, the support chat's ticket box. That covers a member
 * asking about their own profile and misses exactly the people who most need a
 * route: a banned member, someone locked out, a registration that never
 * completed, a vendor, a relative writing on someone's behalf, and anyone with a
 * legal complaint. The site publishes a 24-hour acknowledgement and a 7-day
 * resolution, so the route has to exist for the clock to mean anything.
 *
 * The form is plain and short on purpose. It shows the reference the server
 * issued, because a screen that says "sent" with no reference leaves the person
 * with nothing to quote and staff with nothing to find.
 */
export default function ComplaintPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const [draft, setDraft] = useState<ComplaintDraft>(EMPTY_DRAFT);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fieldError, setFieldError] = useState<"subject" | "message" | null>(null);
  const [result, setResult] = useState<{ reference: string; message: string; copy?: { subject: string; message: string } } | null>(null);
  const referenceRef = useRef<HTMLHeadingElement | null>(null);

  useEffect(() => {
    if (result) referenceRef.current?.focus();
  }, [result]);

  const set = (patch: Partial<ComplaintDraft>) => setDraft((d) => ({ ...d, ...patch }));

  const send = async () => {
    if (busy) return;
    const built = buildComplaintBody(draft);
    setFieldError(built.error);
    setError("");
    if (!built.ok) return;
    setBusy(true);
    try {
      const response = await fetch("/api/complaints", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify(built.body),
      });
      const data = await readApiJson(response);
      const reference = complaintReference(data);
      if (response.ok && reference) {
        const copy = typeof data.copy?.subject === "string" && typeof data.copy?.message === "string"
          ? { subject: data.copy.subject, message: data.copy.message } : undefined;
        setResult({ reference, message: complaintMessage(data, te), copy });
        return;
      }
      if (response.status === 429) {
        setError(
          te
            ? "ఇప్పుడు చాలా ఫిర్యాదులు వస్తున్నాయి. కొన్ని నిమిషాల తర్వాత మళ్లీ ప్రయత్నించండి."
            : "Too many complaints are being received right now. Please try again in a few minutes.",
        );
        return;
      }
      setError(
        apiDisplayMessage(
          data,
          te,
          te
            ? "ఫిర్యాదు నమోదు కాలేదు. మళ్లీ ప్రయత్నించండి."
            : "Your complaint was not recorded. Please try again.",
        ),
      );
    } catch {
      setError(
        te
          ? "ఫిర్యాదు రికార్డ్ అయిందో లేదో కన్ఫర్మ్ చెయ్యలేకపోయాం. మళ్లీ పంపండి — వివరాలు మార్చకుండా పంపితే అదే నంబర్ రావచ్చు."
          : "We could not confirm your complaint was recorded. Send it again: an identical retry can return your original reference.",
      );
    } finally {
      setBusy(false);
    }
  };

  if (result) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 space-y-6">
        <section aria-labelledby="complaint-reference" className="rounded-3xl border border-emerald-200 bg-emerald-50 p-6 text-stone-900 shadow-sm md:p-8">
          <p className="text-xs font-semibold uppercase tracking-widest text-emerald-800">
            {te ? "ఫిర్యాదు రికార్డ్ అయింది" : "Complaint recorded"}
          </p>
          <h1
            id="complaint-reference"
            ref={referenceRef}
            tabIndex={-1}
            className="mt-1 text-2xl font-bold text-[#7A0C2E] md:text-3xl"
          >
            {result.reference}
          </h1>
          <p className="mt-2 text-sm">
            {te
              ? "ఈ నంబర్ రాసుకోండి. ఈ నంబర్‌తోనే మేము మీ ఫిర్యాదును కనుగొంటాం."
              : "Keep this reference number. It is how we find your complaint."}
          </p>
          {result.message ? <p className="mt-3 text-sm">{result.message}</p> : null}
          {result.copy && (
            <div className="mt-4 rounded-xl border border-emerald-200 bg-white p-4 text-sm">
              <h2 className="font-bold">{te ? "మీరు పంపిన ఫిర్యాదు" : "Your complaint as recorded"}</h2>
              <p className="mt-2 break-words font-semibold">{result.copy.subject}</p>
              <p className="mt-1 whitespace-pre-wrap break-words">{result.copy.message}</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => {
              setResult(null);
              setDraft(EMPTY_DRAFT);
            }}
            className="focus-brand mt-4 min-h-11 rounded-full border border-[#7A0C2E] px-4 text-sm font-bold text-[#7A0C2E]"
          >
            {te ? "మరో ఫిర్యాదు పెట్టండి" : "Raise another complaint"}
          </button>
        </section>
        <nav aria-label={te ? "సంబంధిత పేజీలు" : "Related pages"} className="flex flex-wrap gap-3 text-xs">
          <Link href="/help" className="font-bold text-[#7A0C2E] underline">
            {te ? "సహాయం" : "Help"}
          </Link>
          <Link href="/contact" className="font-bold text-[#7A0C2E] underline">
            {te ? "సంప్రదింపు" : "Contact"}
          </Link>
        </nav>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 space-y-6">
      <header className="rounded-3xl border border-[#7A0C2E]/20 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] p-6 text-white shadow-lg md:p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-amber-200">
          {te ? "ఫిర్యాదు" : "Complaint"}
        </p>
        <h1 className="telugu mt-1 text-2xl font-bold md:text-3xl">
          {te ? "ఫిర్యాదు చెయ్యండి" : "Raise a complaint"}
        </h1>
        <p className="telugu mt-2 max-w-2xl text-sm text-amber-100/90">
          {te
            ? "Login ఉన్నా లేకపోయినా ఈ ఫారం పని చేస్తుంది. మీరు పంపిన ఫిర్యాదుకి ఒక నంబర్ వస్తుంది — దాన్ని రాసుకోండి."
            : "This form works whether or not you can log in. You get a reference number for the complaint you send."}
        </p>
      </header>

      <noscript>
        <p className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-stone-900">
          {te ? "ఫిర్యాదు పంపడానికి మీ బ్రౌజర్‌లో JavaScript ఆన్ చెయ్యండి." : "Turn on JavaScript in your browser to send the form."}
        </p>
      </noscript>
      <form
        method="post"
        className="space-y-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
        noValidate
      >
        <div>
          <label htmlFor="complaint-category" className="block text-sm font-bold text-stone-800">
            {te ? "ఏ విషయం?" : "What is it about?"}
          </label>
          <select
            id="complaint-category"
            value={draft.category}
            onChange={(e) => set({ category: e.target.value as ComplaintCategory })}
            className="focus-brand mt-1 min-h-11 w-full rounded-xl border border-stone-300 px-3 text-sm"
          >
            {COMPLAINT_CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {te ? c.te : c.en}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="complaint-subject" className="block text-sm font-bold text-stone-800">
            {te ? "విషయం" : "Subject"}
          </label>
          <p id="complaint-subject-hint" className="mt-1 text-xs text-stone-500">
            {te ? "ఒక లైన్‌లో చెప్పండి." : "One line saying what this is about."}
          </p>
          <input
            id="complaint-subject"
            type="text"
            value={draft.subject}
            onChange={(e) => set({ subject: e.target.value })}
            maxLength={MAX_SUBJECT}
            aria-describedby="complaint-subject-hint"
            aria-invalid={fieldError === "subject" || undefined}
            className="focus-brand mt-1 min-h-11 w-full rounded-xl border border-stone-300 px-3 text-sm"
          />
        </div>

        <div>
          <label htmlFor="complaint-message" className="block text-sm font-bold text-stone-800">
            {te ? "ఏం జరిగింది?" : "What happened?"}
          </label>
          <p id="complaint-message-hint" className="mt-1 text-xs text-stone-500">
            {te
              ? "ఎప్పుడు జరిగింది, ఏం జరిగింది, మీరు ఏం కోరుతున్నారు. స్క్రీన్‌షాట్ ఉంటే మేము రిప్లై ఇచ్చాక పంపొచ్చు."
              : "When it happened, what happened, and what you want us to do. If you have a screenshot, you can send it once we reply."}
          </p>
          <textarea
            id="complaint-message"
            value={draft.message}
            onChange={(e) => set({ message: e.target.value })}
            maxLength={MAX_MESSAGE}
            rows={6}
            aria-describedby="complaint-message-hint"
            aria-invalid={fieldError === "message" || undefined}
            className="focus-brand mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="complaint-contact" className="block text-sm font-bold text-stone-800">
            {te ? "మేము మీకు రిప్లై ఇవ్వడానికి ఫోన్ లేదా ఈమెయిల్" : "Phone or email so we can reply"}
          </label>
          <p id="complaint-contact-hint" className="mt-1 text-xs text-stone-500">
            {te
              ? "ఇది తప్పనిసరి కాదు. ఇవ్వకపోతే ఫిర్యాదు రికార్డ్ అవుతుంది, కానీ మేము మీకు రిప్లై ఇవ్వలేం."
              : "Optional. Without it your complaint is still recorded, but we have no way to reply to you."}
          </p>
          <input
            id="complaint-contact"
            type="text"
            inputMode="email"
            autoComplete="email"
            value={draft.contact}
            onChange={(e) => set({ contact: e.target.value })}
            maxLength={MAX_CONTACT}
            aria-describedby="complaint-contact-hint"
            className="focus-brand mt-1 min-h-11 w-full rounded-xl border border-stone-300 px-3 text-sm"
            placeholder={te ? "ఉదా. 98765 43210" : "e.g. 98765 43210"}
          />
        </div>

        <div>
          <label htmlFor="complaint-profile" className="block text-sm font-bold text-stone-800">
            {te ? "మీ ప్రొఫైల్ ID (తెలిస్తే)" : "Your profile ID (if you know it)"}
          </label>
          <input
            id="complaint-profile"
            type="text"
            value={draft.profileReference}
            onChange={(e) => set({ profileReference: e.target.value })}
            maxLength={MAX_PROFILE_REFERENCE}
            aria-describedby="complaint-profile-hint"
            className="focus-brand mt-1 min-h-11 w-full rounded-xl border border-stone-300 px-3 text-sm"
          />
          <p id="complaint-profile-hint" className="mt-1 text-xs text-stone-500">
            {te ? "తెలియకపోతే ఖాళీగా వదిలెయ్యండి." : "Leave it empty if you do not know it."}
          </p>
        </div>

        {/* Hidden from people, filled by bots. A real submission never sends this. */}
        <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
          <label htmlFor="complaint-website">Leave this field empty</label>
          <input
            id="complaint-website"
            name="website"
            type="text"
            tabIndex={-1}
            autoComplete="off"
            value={draft.website}
            onChange={(e) => set({ website: e.target.value })}
          />
        </div>

        {fieldError ? (
          <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-900">
            {fieldError === "subject"
              ? te
                ? "విషయం కనీసం 4 అక్షరాలు రాయండి."
                : "Write a subject of at least 4 characters."
              : te
                ? "ఏం జరిగిందో కనీసం 10 అక్షరాలు రాయండి."
                : "Describe what happened in at least 10 characters."}
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-900">
            {error}
          </p>
        ) : null}

        <button
          type="submit"
          disabled={busy}
          className="focus-brand min-h-11 rounded-full bg-[#7A0C2E] px-6 text-sm font-bold text-white disabled:opacity-60"
        >
          {busy ? (te ? "పంపుతున్నాం…" : "Sending…") : te ? "ఫిర్యాదు పంపండి" : "Send complaint"}
        </button>
        <p className="text-xs text-stone-500">
          {te
            ? "అత్యవసరం అయితే, ప్రమాదంలో ఉంటే ముందు పోలీస్‌కి లేదా emergency నంబర్‌కి కాల్ చెయ్యండి."
            : "If this is an emergency or you are in danger, call the police or your emergency number first."}
        </p>
      </form>

      <nav aria-label={te ? "సంబంధిత పేజీలు" : "Related pages"} className="flex flex-wrap gap-3 text-xs">
        <Link href="/help" className="font-bold text-[#7A0C2E] underline">
          {te ? "సహాయం" : "Help"}
        </Link>
        <Link href="/contact" className="font-bold text-[#7A0C2E] underline">
          {te ? "సంప్రదింపు" : "Contact"}
        </Link>
        <Link href="/safety" className="font-bold text-[#7A0C2E] underline">
          {te ? "భద్రత" : "Safety"}
        </Link>
        <Link href="/privacy" className="font-bold text-[#7A0C2E] underline">
          {te ? "గోప్యత" : "Privacy"}
        </Link>
      </nav>
    </div>
  );
}
