"use client";

import type { ReactNode } from "react";

import { useLang } from "@/lib/lang";
import {baseLocalePath} from "@/lib/locale-path";
import RouteIntro from "@/components/RouteIntro";
import "./restricted-operations.css";

/**
 * A quiet, shared workspace chrome for every route.
 *
 * Individual pages keep ownership of their content and loading/error states;
 * this frame supplies the common visual language that was previously missing
 * between public directories, member tools, and private workspaces. It is
 * intentionally compact so it never competes with a route's real heading.
 */
type RouteMeta = {
  zone: string;
  zoneTe: string;
  label: string;
  labelTe: string;
  icon: string;
  note: string;
  noteTe: string;
  /** Opening headline of the route's cinematic intro band. */
  headline?: string;
  headlineTe?: string;
  /** One honest sentence under it. */
  lead?: string;
  leadTe?: string;
  /** `compact` keeps tool pages' own headings dominant. */
  intro?: "hero" | "compact" | "none";
};

const DEFAULT_META: RouteMeta = {
  zone: "Mana Vivaha",
  zoneTe: "మన వివాహ",
  label: "Member workspace",
  labelTe: "సభ్యుల పేజీ",
  icon: "✦",
  note: "Clear information, respectful connections, and owner-controlled privacy.",
  noteTe: "స్పష్టమైన సమాచారం, గౌరవమైన పరిచయాలు, ప్రొఫైల్ యజమాని నియంత్రణలో గోప్యత.",
};

const ROUTES: Record<string, Partial<RouteMeta>> = {
  "/me": { zone: "Account", zoneTe: "ఖాతా", label: "My account", labelTe: "నా ఖాతా", icon: "🙋", note: "Your own profile, preferences and privacy in one place.", noteTe: "మీ ప్రొఫైల్, ప్రిఫరెన్సెస్, privacy ఒకే చోట.", headline: "Your account, in your hands", headlineTe: 'మీ ఖాతా — మీ నియంత్రణలో', lead: 'Edit your profile, set partner preferences, and control exactly what other members can see. Nothing becomes public until you choose it.', leadTe: 'మీ ప్రొఫైల్ సవరించుకోండి, ప్రిఫెరెన్సెస్ పెట్టుకోండి, ఇతరులకు ఏం కనిపిస్తుందో మీరే నిర్ణయించండి. మీరు ఎంచుకునే వరకు ఏదీ public కాదు.', intro: "none" },
  "/blog": { zone: "Reading", zoneTe: "చదవండి", label: "Notes", labelTe: "నోట్స్", icon: "✎", note: "Practical writing for Telugu families.", noteTe: "తెలుగు కుటుంబాలకు ఉపయోగకరమైన రచనలు.", headline: "Notes for Telugu families", headlineTe: 'తెలుగు కుటుంబాలకు నోట్స్', lead: 'Practical writing on matrimony, privacy and family conversations — no promises, no fake success stories.', leadTe: 'వివాహం, privacy, కుటుంబ సంభాషణలపై ఉపయోగకరమైన రచనలు — హామీలు లేవు, నకిలీ కథలు లేవు.', intro: "none" },
  "/offline": { zone: "Offline", zoneTe: "ఆఫ్‌లైన్", label: "You are offline", labelTe: "మీరు offline లో ఉన్నారు", icon: "⚡", note: "The network is unreachable.", noteTe: "నెట్‌వర్క్ అందుబాటులో లేదు.", intro: "none" },
  "/register": { zone: "Join", zoneTe: "చేరండి", label: "Create your profile", labelTe: "మీ ప్రొఫైల్ సృష్టించండి", icon: "✍️", note: "Your details stay in your hands; review before you publish.", noteTe: "మీ వివరాలు మీ నియంత్రణలోనే ఉంటాయి; publish చేసే ముందు రివ్యూ చేయండి.", headline: "Create your profile", headlineTe: 'మీ ప్రొఫైల్ సృష్టించండి', lead: 'Your details stay in your hands. Nothing is published until you review it, and the first 3 interest requests are free.', leadTe: 'మీ వివరాలు మీ నియంత్రణలోనే. రివ్యూ చేసే వరకు ఏదీ publish కాదు; మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం.', intro: "none" },
  "/about": { zone: "Mana Vivaha", zoneTe: "మన వివాహ", label: "About", labelTe: "మా గురించి", icon: "ℹ️", note: "What this site is, who it serves, and what it does not claim.", noteTe: "ఈ సైట్ ఏమిటి, ఎవరి కోసం, మేము ఏమి చెప్పుకోము.", intro: "none" },
  "/login": { zone: "Account", zoneTe: "ఖాతా", label: "Secure sign in", labelTe: "సురక్షిత sign in", icon: "🔐", note: "Use your own account to manage requests and privacy.", noteTe: "మీ requests మరియు privacy నిర్వహించడానికి మీ account వాడండి.", headline: "Sign in to your account", headlineTe: 'మీ ఖాతాలోకి sign in', lead: 'Phone number and password. Phone OTP is currently unavailable in this deployment; password recovery runs through a verified email address.', leadTe: 'ఫోన్ నంబర్ మరియు password. ఈ deployment లో phone OTP ప్రస్తుతం అందుబాటులో లేదు; password recovery నిర్ధారించిన email ద్వారా జరుగుతుంది.', intro: "none" },
  "/matches": { zone: "Discover", zoneTe: "వెతకండి", label: "Advanced match search", labelTe: "మెరుగైన సంబంధాల వెతుకుడు", icon: "⌕", note: "Filters describe member-entered preferences; they are not compatibility scores.", noteTe: "Filters సభ్యులు నమోదు చేసిన preferences మాత్రమే; compatibility score కాదు.", headline: "Find the profiles worth your time", headlineTe: 'మీ సమయానికి తగిన ప్రొఫైల్స్', lead: 'Filters describe what members entered themselves. They are not compatibility scores, and no profile is ranked by an invented promise.', leadTe: 'Filters సభ్యులు తామే నమోదు చేసిన వివరాలను మాత్రమే వివరిస్తాయి. అవి compatibility scores కావు.', intro: "none" },
  "/search": { zone: "Discover", zoneTe: "వెతకండి", label: "Profile search", labelTe: "ప్రొఫైల్ వెతుకుడు", icon: "⌕", note: "Open a profile only with the real ID shared by its owner.", noteTe: "Owner share చేసిన నిజమైన ID తోనే profile తెరవండి.", headline: "Open a profile by its real ID", headlineTe: 'నిజమైన ID తో ప్రొఫైల్ తెరవండి', lead: 'Profiles open only with the ID its owner shared. Contact details appear after the owner accepts your interest.', leadTe: 'Owner share చేసిన ID తోనే ప్రొఫైల్ తెరుచుకుంటుంది. ప్రొఫైల్ యజమాని అంగీకరించాకే సంప్రదింపు వివరాలు.', intro: "none" },
  "/second-marriage": { zone: "Discover", zoneTe: "వెతకండి", label: "Second-marriage community", labelTe: "రెండో వివాహ పరిచయాలు", icon: "🤝", note: "A respectful space for members with different life journeys.", noteTe: "వేర్వేరు జీవన ప్రయాణాలున్న సభ్యుల కోసం గౌరవమైన space.", headline: "A respectful second beginning", headlineTe: 'గౌరవమైన రెండో ప్రారంభం', lead: 'A space for members whose life journey took a different path. Details are member-submitted; verify them yourself.', leadTe: 'వేరే జీవన ప్రయాణం ఉన్న సభ్యుల కోసం. వివరాలు సభ్యులు ఇచ్చినవి; స్వయంగా నిర్ధారించుకోండి.', intro: "none" },
  "/spotlight": { zone: "Discover", zoneTe: "వెతకండి", label: "Member spotlight", labelTe: "సభ్యుల spotlight", icon: "✦", note: "Selected profiles appear only when real member data is available.", noteTe: "నిజమైన member data ఉన్నప్పుడే selected profiles కనిపిస్తాయి.", headline: "Member spotlight", headlineTe: 'సభ్యుల spotlight', lead: 'Selected profiles appear only when real member data is available. No invented highlights.', leadTe: 'నిజమైన member data ఉన్నప్పుడే selected profiles కనిపిస్తాయి.', intro: "none" },
  "/requests": { zone: "Connect", zoneTe: "పరిచయాలు", label: "Interest requests", labelTe: "ఆసక్తి రిక్వెస్ట్‌లు", icon: "💌", note: "Interest is not chatting; contact access follows owner acceptance.", noteTe: "ఆసక్తి రిక్వెస్ట్ అంటే చాటింగ్ కాదు; యజమాని అంగీకరించాకే సంప్రదింపు వివరాలు.", headline: "Interest requests", headlineTe: 'ఆసక్తి రిక్వెస్ట్‌లు', lead: 'An interest is not a chat. Contact details unlock only when the profile owner accepts.', leadTe: 'ఆసక్తి రిక్వెస్ట్ అంటే చాటింగ్ కాదు. Owner accept చేసినప్పుడే సంప్రదింపు వివరాలు.', intro: "none" },
  "/saved-searches": { zone: "Connect", zoneTe: "పరిచయాలు", label: "Saved searches", labelTe: "సేవ్ చేసిన వెతుకుడులు", icon: "⌑", note: "Keep useful filters ready without inventing new matches.", noteTe: "ఉపయోగకరమైన filters ను save చేసుకోండి; కొత్త matches ఊహించము.", headline: 'Saved searches and alerts', headlineTe: 'Saved searches మరియు alerts', lead: 'Keep the filters that work, see what is new for each, and switch alerts off at any time. Alerts never invent a match.', leadTe: 'పనిచేసే filters save చేసుకోండి, ప్రతిదానికి కొత్తవి చూడండి, alerts ఎప్పుడైనా ఆఫ్ చేయండి.', intro: "none" },
  "/shortlist": { zone: "Connect", zoneTe: "పరిచయాలు", label: "Shortlist", labelTe: "షార్ట్‌లిస్ట్", icon: "❤️", note: "Saved profiles and private notes only you can read.", noteTe: "మీరు save చేసిన ప్రొఫైళ్లు, మీకు మాత్రమే కనిపించే నోట్స్.", headline: "Your shortlist", headlineTe: 'మీ షార్ట్‌లిస్ట్', lead: 'Profiles you saved, with your own private notes. Only you can see them — never the profile owner or other members.', leadTe: 'మీరు save చేసిన ప్రొఫైళ్లు మరియు మీ సొంత నోట్స్. ఇవి మీకు మాత్రమే కనిపిస్తాయి — ఆ ప్రొఫైల్ యజమానికి లేదా ఇతర సభ్యులకు కాదు.', intro: "none" },
  "/porutham": { zone: "Evidence", zoneTe: "ఆధారాలు", label: "Jathakam review", labelTe: "జాతక రివ్యూ", icon: "📜", note: "No star-only score, invented chart, or marriage verdict.", noteTe: "Star-only score, ఊహించిన chart లేదా వివాహ తీర్పు లేదు.", headline: "Jathakam review, without a verdict", headlineTe: 'తీర్పు లేని జాతక రివ్యూ', lead: 'Read what the two charts say and what they do not. No star-only score, no invented chart, no marriage prediction.', leadTe: 'రెండు జాతకాలు ఏం చెబుతాయో, ఏం చెప్పవో తెలుసుకోండి. Star-only score లేదా వివాహ తీర్పు లేదు.', intro: "none" },
  "/verify": { zone: "Trust", zoneTe: "నమ్మకం", label: "Review status", labelTe: "రివ్యూ స్టేటస్", icon: "✓", note: "A review status describes one submitted item, not every profile claim.", noteTe: "రివ్యూ స్టేటస్ ఒక submitted item గురించి మాత్రమే; profile మొత్తం కాదు.", headline: "Review status", headlineTe: 'రివ్యూ స్టేటస్', lead: 'A review status describes one item that was submitted and checked. It is not a statement about every profile claim.', leadTe: 'రివ్యూ స్టేటస్ submit చేసి పరిశీలించిన ఒక item గురించి మాత్రమే.', intro: "none" },
  "/safety": { zone: "Trust", zoneTe: "నమ్మకం", label: "Safety centre", labelTe: "భద్రతా కేంద్రం", icon: "🛡️", note: "Pause, verify, report, and protect your personal information.", noteTe: "ఆగండి, verify చేయండి, report చేయండి, మీ personal information కాపాడండి.", headline: "Safety centre", headlineTe: 'భద్రతా కేంద్రం', lead: 'Pause, verify, report, block. Advance-money requests are fraud — report them here.', leadTe: 'ఆగండి, verify చేయండి, report చేయండి, block చేయండి. Advance money అడిగితే అది మోసం — ఇక్కడ report చేయండి.', intro: "none" },
  "/privacy": { zone: "Trust", zoneTe: "నమ్మకం", label: "Privacy controls", labelTe: "గోప్యత ఎంపికలు", icon: "🔒", note: "Understand what is recorded and which controls you have.", noteTe: "ఏం record అవుతుందో, మీ controls ఏవో తెలుసుకోండి.", headline: "Privacy controls", headlineTe: 'గోప్యత ఎంపికలు', lead: 'See exactly what is recorded, what other members can see, and which switches are yours.', leadTe: 'ఏం record అవుతుందో, ఇతర సభ్యులు ఏం చూడగలరో, ఏ switches మీవో ఇక్కడ స్పష్టంగా చూడండి.', intro: "none" },
  "/terms": { zone: "Trust", zoneTe: "నమ్మకం", label: "Terms & boundaries", labelTe: "నిబంధనలు & హద్దులు", icon: "§", note: "Transparent boundaries make introductions safer for everyone.", noteTe: "స్పష్టమైన boundaries ప్రతి ఒక్కరికీ introductions ను safer చేస్తాయి.", headline: "Terms and boundaries", headlineTe: 'నిబంధనలు మరియు హద్దులు', lead: 'Clear boundaries make introductions safer for everyone. Please read these before you send an interest.', leadTe: 'స్పష్టమైన హద్దులు అందరికీ introductions ను safer చేస్తాయి.', intro: "none" },
  "/refund": { zone: "Trust", zoneTe: "నమ్మకం", label: "Refund policy", labelTe: "రిఫండ్ విధానం", icon: "₹", note: "Read the current credit and cancellation rules before paying.", noteTe: "చెల్లించే ముందు credit మరియు cancellation rules చదవండి.", headline: "Refund policy", headlineTe: 'వాపసు విధానం', lead: 'Read the current credit and cancellation rules before you pay. Credits are not cash refunds.', leadTe: 'చెల్లించే ముందు credit మరియు cancellation rules చదవండి. Credits cash refunds కావు.', intro: "none" },
  "/biodata": { zone: "Studio", zoneTe: "సాధనాలు", label: "Biodata maker", labelTe: "బయోడేటా maker", icon: "▤", note: "Create a document from details you enter; this tool does not publish a profile.", noteTe: "మీరు ఇచ్చిన వివరాలతో document తయారు చేయండి; profile publish కాదు.", headline: "Biodata maker", headlineTe: 'బయోడేటా maker', lead: 'Build a document from details you type. This tool never publishes a profile on its own.', leadTe: 'మీరు టైప్ చేసిన వివరాలతో document తయారు చేయండి. ఇది స్వంతంగా profile publish చేయదు.', intro: "none" },
  "/lagna-patrika": { zone: "Studio", zoneTe: "సాధనాలు", label: "Lagna Patrika studio", labelTe: "లగ్న పత్రిక studio", icon: "🪔", note: "Prepare a family invitation with the details you choose.", noteTe: "మీరు ఎంచుకున్న వివరాలతో కుటుంబ ఆహ్వానం తయారు చేయండి.", headline: "Lagna Patrika studio", headlineTe: 'లగ్న పత్రిక studio', lead: 'Prepare a family invitation with your own details, your own wording, and your own order.', leadTe: 'మీ వివరాలతో, మీ మాటలతో కుటుంబ ఆహ్వానం తయారు చేసుకోండి.', intro: "none" },
  "/muhurtham": { zone: "Studio", zoneTe: "సాధనాలు", label: "Muhurtham guide", labelTe: "ముహూర్త guide", icon: "◷", note: "Indicative dates need confirmation from a local practitioner.", noteTe: "సూచనాత్మక తేదీలను స్థానిక నిపుణుడితో confirm చేయండి.", headline: "Muhurtham guide", headlineTe: 'ముహూర్త guide', lead: 'Indicative dates need confirmation from a local practitioner. Nothing here is an auspiciousness guarantee.', leadTe: 'సూచనాత్మక తేదీలను స్థానిక నిపుణుడితో నిర్ధారించుకోండి. ఇది శుభత్వ హామీ కాదు.', intro: "none" },
  "/pelli-choopulu": { zone: "Studio", zoneTe: "సాధనాలు", label: "Family introduction guide", labelTe: "పెళ్లి చూపులు guide", icon: "☼", note: "Practical questions and safety guidance for family meetings.", noteTe: "కుటుంబ పరిచయాల కోసం practical questions మరియు safety guidance.", headline: "Pelli choopulu guide", headlineTe: 'పెళ్లి చూపులు guide', lead: 'Practical questions for the first family meeting, plus the safety steps worth agreeing on beforehand.', leadTe: 'మొదటి కుటుంబ పరిచయానికి practical ప్రశ్నలు, ముందే అంగీకరించాల్సిన safety చర్యలు.', intro: "none" },
  "/stories": { zone: "Community", zoneTe: "సమాజం", label: "Member stories", labelTe: "సభ్యుల కథలు", icon: "✺", note: "Stories appear after review when authentic submissions are available.", noteTe: "Authentic submissions రివ్యూ తర్వాతే కనిపిస్తాయి.", headline: "Member stories", headlineTe: 'సభ్యుల కథలు', lead: 'Stories appear after review, and only when members have submitted their own. Nothing is written for them.', leadTe: 'సభ్యులు తామే submit చేసిన కథలు రివ్యూ తర్వాతే కనిపిస్తాయి.', intro: "none" },
  "/castes": { zone: "Community", zoneTe: "సమాజం", label: "Community directory", labelTe: "సంఘాల directory", icon: "◎", note: "Browse community pages without treating them as endorsements or outcomes.", noteTe: "Community pages ను endorsements లేదా outcomes గా భావించవద్దు.", headline: "Community directory", headlineTe: 'సంఘాల directory', lead: 'Browse community pages without reading them as endorsements or outcomes.', leadTe: 'Community pages ను endorsements లేదా outcomes గా భావించవద్దు.', intro: "none" },
  "/districts": { zone: "Community", zoneTe: "సమాజం", label: "District directory", labelTe: "జిల్లాల directory", icon: "⌖", note: "Explore member-submitted profiles by place when available.", noteTe: "లభ్యమైనప్పుడు ప్రాంతం ప్రకారం member-submitted profiles చూడండి.", headline: "District directory", headlineTe: 'జిల్లాల directory', lead: 'Explore member-submitted profiles by place when they are available.', leadTe: 'లభ్యమైనప్పుడు ప్రాంతం ప్రకారం member-submitted profiles చూడండి.', intro: "none" },
  "/channels": { zone: "Community", zoneTe: "సమాజం", label: "Community channels", labelTe: "సమాజ ఛానెళ్లు", icon: "◉", note: "Channel availability is shown honestly; delivery is never assumed.", noteTe: "ఛానెల్ అందుబాటును నిజాయితీగా చూపిస్తాం; సందేశం చేరుతుందని ఊహించము.", headline: "Community channels", headlineTe: 'సమాజ ఛానెళ్లు', lead: 'Channel availability is shown honestly. Delivery is never assumed.', leadTe: 'ఛానెల్ అందుబాటును నిజాయితీగా చూపిస్తాం; సందేశం చేరుతుందని ఊహించము.', intro: "none" },
  "/vendors": { zone: "Wedding services", zoneTe: "వివాహ సేవలు", label: "Wedding vendors", labelTe: "వివాహ vendors", icon: "⌂", note: "Service listings are separate from member verification and match outcomes.", noteTe: "Service జాబితాలు member verification మరియు match outcomes కు వేరు.", headline: "Wedding vendors", headlineTe: 'వివాహ vendors', lead: 'Book the people who make the day. Service listings are separate from member verification and match outcomes.', leadTe: 'వివాహాన్ని నిర్వహించే వారిని ఎంచుకోండి. Service జాబితాలు member verification కు వేరు.', intro: "none" },
  "/pricing": { zone: "Plans", zoneTe: "ప్లాన్లు", label: "Plans & credits", labelTe: "ప్లాన్లు & క్రెడిట్లు", icon: "₹", note: "Review the current price, credit, and owner-acceptance rules.", noteTe: "Current price, credit మరియు owner-acceptance rules చూడండి.", headline: "Plans and pricing", headlineTe: 'ప్లాన్లు & ధరలు', lead: 'First 3 interest requests free. Paid plans are listed on this page; contact access always follows owner acceptance.', leadTe: 'మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం. Paid plans ఈ పేజీలో చూడవచ్చు; సంప్రదింపు వివరాలు ఎప్పుడూ owner acceptance తర్వాతే.', intro: "none" },
  "/referral": { zone: "Community", zoneTe: "సమాజం", label: "Referral studio", labelTe: "రెఫరల్ సాధనాలు", icon: "↗", note: "Share responsibly; never promise a match or invent a member.", noteTe: "బాధ్యతగా share చేయండి; match హామీ ఇవ్వవద్దు.", headline: "Referral studio", headlineTe: 'రెఫరల్ సాధనాలు', lead: 'Share responsibly. Nobody can promise a match, and no member is ever invented to make a referral look good.', leadTe: 'బాధ్యతగా share చేయండి. Match హామీ ఇవ్వలేము; ఎవరూ ఊహించిన సభ్యులు లేరు.', intro: "none" },
  "/events": { zone: "Community", zoneTe: "సమాజం", label: "Parichaya Vedika & bundles", labelTe: "పరిచయ వేదిక & bundles", icon: "✦", note: "Verified gatherings, consented RSVPs, and k-anonymous community insights.", noteTe: "వెరిఫై చేసిన వేదికలు, అనుమతితో RSVP, k-anonymous గణాంకాలు.", headline: "Community events and wedding bundles", headlineTe: 'పరిచయ వేదికలు & వివాహ సేవలు', lead: 'Verified community gatherings, structured vendor bundles, and k-anonymous demand insights without unconsented PII.', leadTe: 'వెరిఫై చేసిన పరిచయ వేదికలు, వివాహ సేవల ప్యాకేజీలు మరియు వ్యక్తిగత గోప్యత కాపాడే గణాంకాలు.', intro: "none" },
  "/org": { zone: "Community", zoneTe: "సమాజం", label: "Organization portal", labelTe: "సంఘ పోర్టల్", icon: "🏛️", note: "Verified community association portal with strict owner-consent boundaries.", noteTe: "Owner అనుమతి నియమాలతో వెరిఫై చేసిన సంఘ పోర్టల్.", headline: "Verified organization portal", headlineTe: 'వెరిఫై చేసిన సంఘ పోర్టల్', lead: 'Curated community directory displaying only public profile summaries; contact details stay locked behind owner acceptance.', leadTe: 'అనుమతించబడిన ప్రొఫైల్ వివరాలు మాత్రమే కనిపిస్తాయి; owner అంగీకారం తర్వాతే సంప్రదింపు వివరాలు.', intro: "none" },
  "/status": { zone: "Trust", zoneTe: "నమ్మకం", label: "System status", labelTe: "సిస్టమ్ స్టేటస్", icon: "◉", note: "Transparent live provider readiness, SLO posture, and disaster-recovery verification.", noteTe: "ప్రత్యక్ష provider స్టేటస్, SLO మరియు DR వెరిఫికేషన్.", headline: "Transparent system status", headlineTe: 'పారదర్శక సిస్టమ్ స్టేటస్', lead: 'Live availability, honest integration readiness, and disaster-recovery verification without fabricated uptime claims.', leadTe: 'నిజాయితీగా ప్రత్యక్ష సిస్టమ్ లభ్యత, ఇంటిగ్రేషన్ స్టేటస్ మరియు DR వెరిఫికేషన్.', intro: "none" },
  // Visitor pages that are not a member workspace. Each one names the page the
  // visitor is actually on, in the shape /about set on 15 December: a context of
  // its own, no intro band (the page owns its h1), and everyday English kept in
  // English only where Telugu speakers use it (QR, link, biodata, report).
  "/contact": { zone: "Help", zoneTe: "సహాయం", label: "Contact", labelTe: "సంప్రదింపు", icon: "✉️", note: "How to reach support, and what a contact QR does.", noteTe: "support కి ఎలా చేరుకోవాలి, సంప్రదింపు QR ఏం చేస్తుంది.", intro: "none" },
  "/contact/resolve": { zone: "Help", zoneTe: "సహాయం", label: "Contact link", labelTe: "సంప్రదింపు లింక్", icon: "🔗", note: "A one-time link from a member's contact QR. The number stays masked here.", noteTe: "సభ్యుడి సంప్రదింపు QR నుంచి వచ్చిన ఒకసారి లింక్. నంబర్ ఇక్కడ కనిపించదు.", intro: "none" },
  "/compare": { zone: "Studio", zoneTe: "సాధనాలు", label: "Profile comparison", labelTe: "ప్రొఫైల్ పోలిక", icon: "⇄", note: "Member-entered details side by side. No compatibility verdict.", noteTe: "సభ్యులు నమోదు చేసిన వివరాలు పక్కపక్కన. సరిపోలిక తీర్పు ఇవ్వదు.", intro: "none" },
  "/bureau": { zone: "Plans", zoneTe: "ప్లాన్లు", label: "Bureau and agent plans", labelTe: "బ్యూరో, ఏజెంట్ ప్లాన్లు", icon: "🏢", note: "Request-credit plans for bureaus and agents. No bulk registration or monthly report.", noteTe: "బ్యూరోలు, ఏజెంట్లకు రిక్వెస్ట్-క్రెడిట్ ప్లాన్లు. ఒకేసారి చాలా మంది నమోదు, నెలవారీ report లేదు.", intro: "none" },
  "/p": { zone: "Reading", zoneTe: "చదవండి", label: "Information page", labelTe: "సమాచార పేజీ", icon: "▤", note: "A page the site owner published. It is not a member profile.", noteTe: "సైట్ యజమాని ప్రచురించిన పేజీ. ఇది సభ్యుల ప్రొఫైల్ కాదు.", intro: "none" },
  "/r": { zone: "Community", zoneTe: "సమాజం", label: "Referral code", labelTe: "ఆహ్వాన సంకేతం", icon: "↗", note: "An invite someone shared. The code decides the reward.", noteTe: "ఎవరో పంచుకున్న ఆహ్వానం. reward ఆ సంకేతం మీద ఆధారపడుతుంది.", intro: "none" },
  "/referral/register": { zone: "Community", zoneTe: "సమాజం", label: "Partner sign-up", labelTe: "భాగస్వామి నమోదు", icon: "🤝", note: "Sign up as a referral partner. Your link and payouts work after approval.", noteTe: "రెఫరల్ భాగస్వామిగా నమోదు. ఆమోదం తర్వాతే మీ లింక్, చెల్లింపులు పనిచేస్తాయి.", intro: "none" },
  "/review": { zone: "Evidence", zoneTe: "ఆధారాలు", label: "Family review link", labelTe: "కుటుంబ రివ్యూ లింక్", icon: "📜", note: "A link a member shared for family review. It opens one biodata.", noteTe: "కుటుంబ రివ్యూ కోసం సభ్యుడు పంచుకున్న లింక్. ఒక బయోడేటా మాత్రమే తెరుచుకుంటుంది.", intro: "none" },
  "/vendors/campaign": { zone: "Wedding services", zoneTe: "వివాహ సేవలు", label: "Business campaign", labelTe: "వ్యాపార ప్రచారం", icon: "📢", note: "A campaign page for one business. Reach and results are not promised.", noteTe: "ఒక వ్యాపారం కోసం ప్రచార పేజీ. ఎంత మంది చూస్తారని హామీ లేదు.", intro: "none" },
  "/vendors/kit": { zone: "Wedding services", zoneTe: "వివాహ సేవలు", label: "Promo share kit", labelTe: "ప్రచార సామగ్రి", icon: "🧰", note: "Posters and text a business can share itself.", noteTe: "వ్యాపారం తానే పంచుకోవడానికి పోస్టర్లు, మాటలు.", intro: "none" },
  "/vendors/register": { zone: "Wedding services", zoneTe: "వివాహ సేవలు", label: "Business sign-up", labelTe: "వ్యాపార నమోదు", icon: "⌂", note: "Add a business to the directory. Listing is separate from member verification.", noteTe: "వ్యాపారాన్ని జాబితాలో చేర్చండి. జాబితా సభ్యుల వెరిఫైకి వేరు.", intro: "none" },
};

/**
 * Routes that never show the context bar. Two honest reasons: the page owns its
 * own header (a member workspace, or a tool with its own hero), or it is a staff
 * surface, where the frame deliberately shows no trail at all. A visitor page
 * that is neither declares a context of its own above instead of inheriting the
 * member-workspace fallback.
 */
const NO_CONTEXT_BAR = new Set([
  "/matches", "/me", "/requests", "/register", "/login", "/shortlist", "/saved-searches", "/search",
  "/pricing", "/verify", "/safety", "/privacy", "/terms", "/refund", "/status", "/biodata",
  "/lagna-patrika", "/muhurtham", "/pelli-choopulu", "/porutham", "/second-marriage", "/spotlight",
  "/districts", "/castes", "/channels", "/stories", "/events", "/org", "/blog", "/referral",
  "/vendors", "/offline",
]);

/**
 * The route a page belongs to: its own directory when that directory declares a
 * context, otherwise its first segment. /vendors/kit is the kit, not the vendor
 * directory, so a nested entry wins; anything without one (a vendor id, a review
 * token, a CMS slug) still lands on its parent route.
 */
function routeKey(pathname: string): string {
  if (pathname === "/") return "/";
  const segments = pathname.split("/").filter(Boolean);
  if (segments.length > 1) {
    const nested = `/${segments[0]}/${segments[1]}`;
    if (ROUTES[nested]) return nested;
  }
  return `/${segments[0] || ""}`;
}

export default function RouteFrame({ children }: { children: ReactNode }) {
  const pathname = baseLocalePath(useBasePathname() || "/");
  const { lang } = useLang();
  const te = lang === "te";
  const key = routeKey(pathname);
  const meta = { ...DEFAULT_META, ...(ROUTES[key] || {}) } as RouteMeta;
  // Blog articles carry their own h1 (the article title); the generic blog intro
  // band would add a second h1, so fall back to the slim context bar there.
  const isBlogArticle = key === "/blog" && pathname.split("/").filter(Boolean).length > 1;
  if (isBlogArticle) meta.intro = "none";
  const isHome = key === "/";
  const isPrivate = ["/admin", "/control", "/owner", "/growth"].includes(key);

  return (
    <div className="route-frame" data-route={key.slice(1) || "home"} data-private={isPrivate ? "true" : "false"}>
      {!isHome && meta.intro !== "none" && Boolean(meta.headline) && (
        <RouteIntro
          eyebrow={te ? meta.zoneTe : meta.zone}
          title={(te ? meta.headlineTe : meta.headline) || meta.headline || ""}
          lead={te ? meta.leadTe || meta.lead : meta.lead}
          telugu={te}
          glyph={meta.icon}
          size={meta.intro === "compact" ? "compact" : "hero"}
        />
      )}
      {!isHome && !isPrivate && !NO_CONTEXT_BAR.has(key) && !(key === "/search" && pathname !== "/search") && (meta.intro === "none" || !meta.headline) && (
        <aside className="route-context" aria-label={te ? "పేజీ context" : "Page context"}>
          <div className="route-context__inner">
            <span className="route-context__icon" aria-hidden="true">{meta.icon}</span>
            <span className="route-context__zone">{te ? meta.zoneTe : meta.zone}</span>
            <span className="route-context__slash" aria-hidden="true">/</span>
            <span className="route-context__label">{te ? meta.labelTe : meta.label}</span>
            <span className="route-context__note">{te ? meta.noteTe : meta.note}</span>
            <span className="route-context__live"><i aria-hidden="true" />{te ? "ఈ పేజీ" : "This page"}</span>
          </div>
        </aside>
      )}
      <div className="route-frame__content">{children}</div>
    </div>
  );
}

import {useBasePathname} from "@/lib/locale-navigation";
