"use client";

import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Flame,
  HardDrive,
  Mail,
  Settings,
  Camera,
  CreditCard,
  Mic,
  ScanFace,
  Flag,
  Handshake,
  HeartHandshake,
  ScrollText,
  Wallet,
  Contact,
  Plus,
  RotateCw,
  Star,
  Store,
  BarChart3,
  Building2,
  Gift,
  Landmark,
  Megaphone,
  Radio,
  SlidersHorizontal,
  Users,
  Wrench,
  Zap,
  Bell,
  BellOff,
  CheckCircle2,
  ClipboardList,
  Crown,
  HardHat,
  Info,
  Loader2,
  Lock,
  MessageCircle,
  PartyPopper,
  ShieldCheck,
  Smartphone,
  XCircle,
} from "lucide-react";

type Tone = { Icon: typeof Info; tone: string; spin?: boolean };

/**
 * Renders a status sentence whose leading character is an emoji codepoint as a
 * real icon plus the plain sentence. The string itself is never rewritten, so
 * any outbound copy (SMS, WhatsApp, email) keeps the plain-text form.
 */
const MAP: Record<string, Tone> = {
  "✅": { Icon: CheckCircle2, tone: "text-emerald-600" },
  "✔": { Icon: CheckCircle2, tone: "text-emerald-600" },
  "❌": { Icon: XCircle, tone: "text-red-600" },
  "⚠": { Icon: AlertTriangle, tone: "text-amber-600" },
  "ℹ": { Icon: Info, tone: "text-sky-700" },
  "🔔": { Icon: Bell, tone: "text-emerald-700" },
  "🔕": { Icon: BellOff, tone: "text-slate-600" },
  "🎉": { Icon: PartyPopper, tone: "text-amber-600" },
  "📲": { Icon: Smartphone, tone: "text-current" },
  "⏳": { Icon: Loader2, tone: "text-current", spin: true },
  "📋": { Icon: ClipboardList, tone: "text-current" },
  "🔒": { Icon: Lock, tone: "text-current" },
  "👑": { Icon: Crown, tone: "text-amber-600" },
  "👷": { Icon: HardHat, tone: "text-current" },
  "📊": { Icon: BarChart3, tone: "text-current" },
  "👥": { Icon: Users, tone: "text-current" },
  "🏛": { Icon: Landmark, tone: "text-current" },
  "📡": { Icon: Radio, tone: "text-current" },
  "📱": { Icon: Smartphone, tone: "text-current" },
  "🛠": { Icon: Wrench, tone: "text-current" },
  "⚡": { Icon: Zap, tone: "text-amber-600" },
  "🎛": { Icon: SlidersHorizontal, tone: "text-current" },
  "🏢": { Icon: Building2, tone: "text-current" },
  "🎁": { Icon: Gift, tone: "text-current" },
  "📢": { Icon: Megaphone, tone: "text-current" },
  "🛡": { Icon: ShieldCheck, tone: "text-current" },
  "📇": { Icon: Contact, tone: "text-current" },
  "➕": { Icon: Plus, tone: "text-emerald-700" },
  "🧰": { Icon: Wrench, tone: "text-current" },
  "🏪": { Icon: Store, tone: "text-current" },
  "🌟": { Icon: Star, tone: "text-amber-600" },
  "🔄": { Icon: RotateCw, tone: "text-current" },
  "💑": { Icon: HeartHandshake, tone: "text-current" },
  "🤝": { Icon: Handshake, tone: "text-current" },
  "🚩": { Icon: Flag, tone: "text-red-600" },
  "💰": { Icon: Wallet, tone: "text-emerald-700" },
  "📝": { Icon: ScrollText, tone: "text-current" },
  "📸": { Icon: Camera, tone: "text-current" },
  "🎙": { Icon: Mic, tone: "text-current" },
  "💳": { Icon: CreditCard, tone: "text-current" },
  "🤳": { Icon: ScanFace, tone: "text-current" },
  "💌": { Icon: Mail, tone: "text-current" },
  "🔥": { Icon: Flame, tone: "text-amber-600" },
  "💾": { Icon: HardDrive, tone: "text-current" },
  "⚙": { Icon: Settings, tone: "text-current" },
  "⬇": { Icon: ArrowDown, tone: "text-current" },
  "⬆": { Icon: ArrowUp, tone: "text-current" },
  "💬": { Icon: MessageCircle, tone: "text-current" },
};

const EMOJI_LEAD = /^([\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u2139\u2049\u203C\u24C2\u3030\u303D\u3297\u3299])\uFE0F?/u;

export default function StatusText({ text, className = "" }: { text: string; className?: string }) {
  const match = text.match(EMOJI_LEAD);
  const entry = match ? MAP[match[1]] : undefined;
  if (!match || !entry) return <>{text}</>;
  const rest = text.slice(match[0].length).trimStart();
  const { Icon, tone, spin } = entry;
  return (
    <span className={`inline-flex items-start gap-1.5 ${className}`}>
      <Icon aria-hidden="true" className={`mt-[2px] h-3.5 w-3.5 shrink-0 ${tone} ${spin ? "animate-spin" : ""}`} />
      <span>{rest}</span>
    </span>
  );
}
