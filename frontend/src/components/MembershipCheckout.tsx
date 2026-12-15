"use client";
/**
 * ₹200 paid membership checkout.
 *
 * BUILT, SWITCHED OFF. This component renders nothing at all unless the server
 * reports the checkout as open (GET /api/pay/membership/config returns 404 while
 * PAY_MEMBERSHIP_CHECKOUT_ENABLED is off), so the live pricing page is unchanged.
 * The price comes from the server; the browser never sends an amount.
 */
import { useEffect, useState } from "react";
import { apiDisplayMessage, authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";

type Tier = {
  code: string; price: number; currency: string; label_en: string; label_telugu: string;
  validity_days: number; credits: number;
};
type Config = { enabled: boolean; provider: string; tier: Tier };
type Order = { id: string; final_amount: number; provider_order_id?: string };
type Checkout = {
  kind?: string; key_id?: string; provider_order_id?: string;
  amount_paise?: number; currency?: string; url?: string;
};
type Note = { te: string; en: string };

declare global { interface Window { Razorpay?: any } }

function loadRazorpay(): Promise<boolean> {
  if (typeof window === "undefined") return Promise.resolve(false);
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

function memberId(): string {
  try { return (localStorage.getItem("tsap_id") || "").trim().toUpperCase(); } catch { return ""; }
}

export default function MembershipCheckout() {
  const { lang } = useLang();
  const te = lang === "te";
  const [cfg, setCfg] = useState<Config | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<Note | null>(null);
  const [done, setDone] = useState<Note | null>(null);

  useEffect(() => {
    let live = true;
    fetch("/api/pay/membership/config", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!live || !d || d.enabled !== true || !d.tier) return;
        setCfg(d as Config);
      })
      .catch(() => { /* closed or unreachable: the page says what it says today */ });
    return () => { live = false; };
  }, []);

  const verify = async (order: Order, payload: Record<string, string>) => {
    const r = await fetch("/api/pay/membership/verify", {
      method: "POST",
      headers: { ...authHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ order_id: order.id, ...payload }),
    });
    const d = await readApiJson(r);
    if (r.ok && d?.success) {
      setDone({ te: "✅ సభ్యత్వం యాక్టివ్ అయింది.", en: "✅ Membership is active." });
      return;
    }
    setNote({
      te: apiDisplayMessage(d, true, "చెల్లింపును నిర్ధారించలేకపోయాం. డబ్బు కట్ అయితే చెల్లింపు ఐడీతో సహాయ బృందాన్ని సంప్రదించండి."),
      en: apiDisplayMessage(d, false, "We could not confirm the payment. If money was debited, contact support with the payment ID."),
    });
  };

  const payNow = async () => {
    const tsap = memberId();
    if (!tsap) {
      setNote({ te: "ముందుగా లాగిన్ అవ్వండి.", en: "Sign in first." });
      return;
    }
    setBusy(true);
    setNote(null);
    try {
      const r = await fetch("/api/pay/membership/order", {
        method: "POST",
        headers: { ...authHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify({ tsap_id: tsap }),
      });
      const d = await readApiJson(r);
      if (!r.ok || !d?.order) {
        setNote({
          te: apiDisplayMessage(d, true, "చెల్లింపు ప్రారంభం కాలేదు. డబ్బు కట్ అవ్వలేదు."),
          en: apiDisplayMessage(d, false, "The payment could not be started. Nothing was charged."),
        });
        return;
      }
      const order = d.order as Order;
      const checkout = (d.checkout || {}) as Checkout;
      if (checkout.kind === "redirect" && checkout.url) {
        window.location.assign(checkout.url);
        return;
      }
      if (checkout.kind !== "razorpay_script" || !checkout.key_id) {
        setNote({
          te: "ఈ చెల్లింపు విధానం ఇంకా అందుబాటులో లేదు. డబ్బు పంపవద్దు.",
          en: "This payment method is not available yet. Please do not send money.",
        });
        return;
      }
      const loaded = await loadRazorpay();
      if (!loaded || !window.Razorpay) {
        setNote({ te: "చెల్లింపు విండో తెరవలేకపోయాం. మళ్లీ ప్రయత్నించండి.", en: "The payment window could not open. Try again." });
        return;
      }
      const rzp = new window.Razorpay({
        key: checkout.key_id,
        order_id: checkout.provider_order_id || order.provider_order_id,
        amount: checkout.amount_paise,
        currency: checkout.currency || "INR",
        name: te ? "మన వివాహ" : "Mana Vivaha",
        description: te ? cfg?.tier.label_telugu : cfg?.tier.label_en,
        handler: (resp: any) => {
          void verify(order, {
            razorpay_order_id: resp?.razorpay_order_id || "",
            razorpay_payment_id: resp?.razorpay_payment_id || "",
            razorpay_signature: resp?.razorpay_signature || "",
          });
        },
        prefill: {},
        theme: { color: "#7A0C2E" },
        modal: {
          ondismiss: () => setNote({
            te: "చెల్లింపు విండో మూసుకుంది. ఆర్డర్ 24 గంటలు చెల్లుబాటు.",
            en: "The payment window closed. The order stays valid for 24 hours.",
          }),
        },
      });
      rzp.open();
    } catch {
      setNote({ te: "అనుసంధాన సమస్య. మళ్లీ ప్రయత్నించండి.", en: "Connection problem. Try again." });
    } finally {
      setBusy(false);
    }
  };

  if (!cfg) return null;
  if (done) {
    return (
      <div role="status" className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm font-bold text-green-800">
        {te ? done.te : done.en}
      </div>
    );
  }

  const tier = cfg.tier;
  return (
    <div className="rounded-2xl border border-[#7A0C2E]/20 bg-white p-5 shadow-sm">
      <div className="flex items-baseline justify-between gap-3">
        <div className="text-lg font-bold text-[#7A0C2E]">{te ? tier.label_telugu : tier.label_en}</div>
        <div className="text-2xl font-extrabold text-[#7A0C2E]">₹{tier.price}</div>
      </div>
      <ul className={`mt-2 space-y-1 text-xs text-gray-700 ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>
        <li>{te ? `${tier.credits} ఆసక్తి రిక్వెస్ట్‌లు` : `${tier.credits} interest requests`}</li>
        <li>{te ? `${tier.validity_days} రోజుల చెల్లుబాటు` : `${tier.validity_days}-day validity`}</li>
      </ul>
      <button
        type="button"
        onClick={payNow}
        disabled={busy}
        className="mt-4 min-h-11 w-full rounded-xl bg-[#7A0C2E] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#5f0923] disabled:opacity-50"
      >
        {busy ? "…" : te ? `₹${tier.price} చెల్లించండి` : `Pay ₹${tier.price}`}
      </button>
      {note && (
        <p role="status" className={`mt-2 text-xs text-amber-900 ${te ? "telugu" : ""}`}>
          {te ? note.te : note.en}
        </p>
      )}
    </div>
  );
}
