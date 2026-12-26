"use client";

/**
 * The erasure queue. Read-only, and that is deliberate: a control that marked an erase
 * resolved would be the only claim in the system that no audit line records, and a
 * "retry now" button would let an operator believe a click fixes what the hourly sweep
 * could not. The sweep is the only retry.
 *
 * WHAT THIS PAGE CANNOT SAY, and must not look like it can: whether the person is still
 * readable from a store that failed. Nothing re-reads a store after an erasure, so a
 * failed identity step here is the same row whether the rows were already blanked or the
 * name is still there. That needs a per-store read-back and it does not exist yet.
 *
 * Operator copy only, English only: this is a staff screen, and the one thing it must not
 * do is put a sentence in front of a member.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/api";

type Outstanding = { stores: string[]; media: string[]; unexaminable: string[]; total: number };

type Row = {
  tsap_id: string;
  state: string;
  requested_at: string;
  due_at: string;
  erased_at: string;
  outstanding: Outstanding;
  ledger_line: boolean;
  complete: boolean;
  escalated: boolean;
  token_version: number;
};

type Detail = {
  tsap_id: string;
  state: string;
  completion: { complete: boolean; why: string; erased_at: string };
  outstanding: Outstanding;
  ledger: { line_present: boolean; line: Record<string, unknown> | null; unreadable_lines: number; note: string };
  last_erase: {
    found: boolean; at: string; source: string; failed_stores: string[];
    stores: Record<string, unknown>; outstanding_payouts_owner_erased: number;
  };
  attempts: {
    known: boolean;
    why?: string;
    entries?: { name: string; attempts: number; first_failed_at: string; last_failed_at: string; last_error: string }[];
    escalated_at?: string;
  };
  token_version: number;
};

function stamp(value: string): string {
  if (!value) return "—";
  const at = new Date(value);
  if (Number.isNaN(at.getTime())) return value;
  return at.toISOString().replace("T", " ").slice(0, 16) + " UTC";
}

export default function AdminErasuresClient() {
  const [rows, setRows] = useState<Row[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "auth" | "error">("loading");
  const [msg, setMsg] = useState("");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [detailId, setDetailId] = useState("");
  const sequence = useRef(0);

  const load = useCallback(async () => {
    const request = ++sequence.current;
    setStatus("loading");
    setMsg("");
    const { ok, status: code, data, errorTelugu } = await apiFetch<{ erasures?: Row[]; incomplete?: number }>(
      "/api/admin/erasures", { admin: true, cache: "no-store" });
    if (request !== sequence.current) return;
    if (!ok) {
      setStatus(code === 401 || code === 403 ? "auth" : "error");
      setMsg(errorTelugu);
      return;
    }
    if (!Array.isArray(data?.erasures)) { setStatus("error"); return; }
    setRows(data.erasures);
    setStatus("ready");
  }, []);

  const open = useCallback(async (id: string) => {
    setDetailId(id);
    setDetail(null);
    const { ok, data } = await apiFetch<Detail>(`/api/admin/erasures/${encodeURIComponent(id)}`,
      { admin: true, cache: "no-store" });
    if (ok) setDetail(data);
  }, []);

  useEffect(() => { void load(); return () => { sequence.current++; }; }, [load]);

  if (status === "auth") {
    return (
      <div className="mx-auto max-w-3xl px-4 py-10">
        <h1 className="text-lg font-bold text-slate-800">Erasures</h1>
        <p className="mt-3 text-sm text-slate-600">
          This queue is owner-only. Sign in with the owner key to read it.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="flex items-baseline justify-between gap-4">
        <h1 className="text-lg font-bold text-slate-800">Erasures</h1>
        <button type="button" onClick={() => { void load(); }}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-bold text-slate-600 hover:bg-slate-100">
          Refresh
        </button>
      </div>

      <p className="mt-2 text-xs leading-relaxed text-slate-600">
        Complete means three facts together: the row is blanked, both outstanding lists are empty,
        and the ledger line exists. An erase with no ledger line is not permanent — a restore of an
        earlier snapshot would bring the account back.
      </p>
      <p className="mt-1 text-xs leading-relaxed text-slate-600">
        This screen cannot tell you whether a person is still readable from a store that failed.
        Nothing re-reads a store after an erasure.
      </p>

      {status === "loading" && <p className="mt-6 text-xs text-slate-500">Loading…</p>}
      {status === "error" && <p className="mt-6 text-xs text-rose-800">{msg || "The queue could not be read."}</p>}

      {status === "ready" && rows.length === 0 && (
        <p className="mt-6 text-sm text-slate-600">No erasure has been requested.</p>
      )}

      {rows.length > 0 && (
        <table className="mt-6 w-full text-left text-xs">
          <thead className="text-slate-500">
            <tr>
              <th className="py-2">Account</th>
              <th className="py-2">State</th>
              <th className="py-2">Due</th>
              <th className="py-2">Outstanding</th>
              <th className="py-2">Ledger</th>
              <th className="py-2">Complete</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row: Row) => (
              <tr key={row.tsap_id} className="cursor-pointer border-t border-slate-100 hover:bg-slate-50"
                onClick={() => { void open(row.tsap_id); }}>
                <td className="py-2 font-mono">{row.tsap_id}</td>
                <td className="py-2">{row.state}{row.escalated ? " · escalated" : ""}</td>
                <td className="py-2">{stamp(row.due_at)}</td>
                <td className="py-2">{row.outstanding.total === 0 ? "none" : row.outstanding.total}</td>
                <td className="py-2">{row.ledger_line ? "line present" : "NO LINE"}</td>
                <td className="py-2 font-bold">{row.complete ? "yes" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {detailId && (
        <section className="mt-8 rounded-2xl border border-slate-200 p-4">
          <div className="flex items-baseline justify-between gap-4">
            <h2 className="font-mono text-sm font-bold text-slate-800">{detailId}</h2>
            <button type="button" onClick={() => { setDetailId(""); setDetail(null); }}
              className="text-xs font-bold text-slate-500 hover:text-slate-800">Close</button>
          </div>

          {!detail && <p className="mt-3 text-xs text-slate-600">Loading…</p>}

          {detail && (
            <div className="mt-3 space-y-4 text-xs leading-relaxed text-slate-700">
              <div>
                <p className="font-bold text-slate-800">Did it complete?</p>
                <p>{detail.completion.complete ? "Yes." : "No — " + detail.completion.why}</p>
                <p className="text-slate-500">Erased at {stamp(detail.completion.erased_at)}</p>
              </div>

              <div>
                <p className="font-bold text-slate-800">What is outstanding</p>
                <p>Stores: {detail.outstanding.stores.length ? detail.outstanding.stores.join(", ") : "none"}</p>
                <p>Media names: {detail.outstanding.media.length ? detail.outstanding.media.join(", ") : "none"}</p>
                {detail.outstanding.unexaminable.length > 0 && (
                  <p className="text-rose-800">
                    Cannot be examined and will never unlink: {detail.outstanding.unexaminable.join(", ")}
                  </p>
                )}
              </div>

              <div>
                <p className="font-bold text-slate-800">Which steps failed, from the audit line</p>
                {detail.last_erase.found ? (
                  <>
                    <p className="text-slate-500">
                      Erase of {stamp(detail.last_erase.at)} from {detail.last_erase.source || "unknown source"}
                    </p>
                    {detail.last_erase.failed_stores.length === 0 && <p>No step failed in that run.</p>}
                    {Object.entries(detail.last_erase.stores).map(([name, value]) => {
                      const record = value && typeof value === "object" ? value as Record<string, unknown> : null;
                      const error = record && typeof record.error === "string" ? record.error : "";
                      return (
                        <p key={name} className={error ? "text-rose-800" : "text-slate-600"}>
                          {name}: {error || JSON.stringify(value)}
                        </p>
                      );
                    })}
                  </>
                ) : (
                  <p>No audit line for this account.</p>
                )}
                <p className="mt-1 text-slate-500">
                  This is what the erase saw when it ran, not what the store holds now.
                </p>
              </div>

              <div>
                <p className="font-bold text-slate-800">Ledger</p>
                <p>{detail.ledger.line_present ? "A line exists: a restore replays this erasure." : detail.ledger.note}</p>
                <p className="text-slate-500">{detail.ledger.unreadable_lines} line(s) in the ledger cannot be read.</p>
              </div>

              <div>
                <p className="font-bold text-slate-800">How long has this been failing?</p>
                {detail.attempts.known ? (
                  (detail.attempts.entries || []).length === 0 ? (
                    <p>Nothing is outstanding.</p>
                  ) : (
                    (detail.attempts.entries || []).map((entry: { name: string; attempts: number; first_failed_at: string; last_failed_at: string; last_error: string }) => (
                      <p key={entry.name} className={entry.attempts >= 3 ? "text-rose-800" : "text-slate-600"}>
                        {entry.name}: {entry.attempts} attempt(s) since {stamp(entry.first_failed_at)}
                        {entry.last_error ? " — " + entry.last_error : ""}
                      </p>
                    ))
                  )
                ) : (
                  <p>Not known. {detail.attempts.why || ""}</p>
                )}
                {detail.attempts.escalated_at ? (
                  <p className="text-rose-800">Escalated at {stamp(detail.attempts.escalated_at)}.</p>
                ) : null}
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
