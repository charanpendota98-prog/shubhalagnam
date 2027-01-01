"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";

import Link from "@/components/LocaleLink";
import {
  BadgeCheck,
  MapPin,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Users,
} from "lucide-react";
import { useLang } from "@/lib/lang";
import {
  CASTES,
  CASTE_TELUGU,
  HEIGHTS,
  AP_DISTRICTS_DETAILED,
  DISTRICT_TELUGU,
  NRI_COUNTRIES,
  TS_DISTRICTS_DETAILED,
  heightLabel,
  sortUniqueOptions,
} from "@/lib/telugu-data";

type Region = "ALL" | "TS" | "AP" | "NRI";
type DistrictOption = { en: string; te: string; state: "TS" | "AP" | "NRI" };

const QUICK_CHIPS = [
  { label: "Housewife", te: "గృహిణి" },
  { label: "Software", te: "సాఫ్ట్‌వేర్" },
  { label: "Govt", te: "గవర్నమెంట్ ఉద్యోగం" },
  { label: "Second Marriage", te: "పునర్వివాహం" },
  { label: "Reddy", te: "రెడ్డి" },
  { label: "Kamma", te: "కమ్మ" },
  { label: "Kapu", te: "కాపు" },
  { label: "Arya Vysya", te: "ఆర్య వైశ్య" },
  { label: "Brahmin", te: "బ్రాహ్మణ" },
  { label: "Yadava", te: "యాదవ" },
  { label: "Munnuru Kapu", te: "మున్నూరు కాపు" },
  { label: "Padmashali", te: "పద్మశాలి" },
  { label: "Goud", te: "గౌడ్" },
  { label: "Mudiraj", te: "ముదిరాజ్" },
  { label: "NRI", te: "NRI సంబంధాలు" },
];

function regionLabel(region: "TS" | "AP" | "NRI", te: boolean) {
  if (region === "TS") return te ? "తెలంగాణ" : "Telangana";
  if (region === "AP") return te ? "ఆంధ్రప్రదేశ్" : "Andhra Pradesh";
  return "NRI";
}

export default function HomeMatchSearch() {
  const router = useLocaleRouter();
  const te = useLang().lang === "te";
  const [gender, setGender] = useState<"Bride" | "Groom">("Bride");
  const [region, setRegion] = useState<Region>("ALL");
  const [caste, setCaste] = useState("");
  const [district, setDistrict] = useState("");
  const [minAge, setMinAge] = useState(18);
  const [maxAge, setMaxAge] = useState(60);
  const [minHeight, setMinHeight] = useState("");
  const [maxHeight, setMaxHeight] = useState("");
  const [adjusted, setAdjusted] = useState(false);
  const [casteOpen, setCasteOpen] = useState(false);
  const casteInputRef = useRef<HTMLInputElement | null>(null);
  const [casteQuery, setCasteQuery] = useState("");
  const [districtOpen, setDistrictOpen] = useState(false);
  const districtInputRef = useRef<HTMLInputElement | null>(null);
  const [districtQuery, setDistrictQuery] = useState("");
  const casteRef = useRef<HTMLDivElement>(null);
  const districtRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onOutside = (event: MouseEvent) => {
      if (casteRef.current && !casteRef.current.contains(event.target as Node)) setCasteOpen(false);
      if (districtRef.current && !districtRef.current.contains(event.target as Node)) setDistrictOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  // Focus the search box without letting the browser scroll to it: autoFocus
  // forced a scroll adjustment on every open and moved the card under the finger.
  useEffect(() => {
    if (casteOpen) casteInputRef.current?.focus({ preventScroll: true });
  }, [casteOpen]);
  useEffect(() => {
    if (districtOpen) districtInputRef.current?.focus({ preventScroll: true });
  }, [districtOpen]);

  const casteOptions = useMemo(() => sortUniqueOptions(CASTES), []);
  const filteredCastes = useMemo(() => {
    const q = casteQuery.trim().toLowerCase();
    if (!q) return casteOptions;
    return casteOptions.filter((name) => {
      const teluguName = CASTE_TELUGU[name] || "";
      return name.toLowerCase().includes(q) || teluguName.toLowerCase().includes(q);
    });
  }, [casteOptions, casteQuery]);

  const districtOptions = useMemo<DistrictOption[]>(() => {
    const list: DistrictOption[] = [];
    if (region === "ALL" || region === "TS") {
      list.push(...TS_DISTRICTS_DETAILED.map((d) => ({ en: d.en, te: d.te, state: "TS" as const })));
    }
    if (region === "ALL" || region === "AP") {
      list.push(...AP_DISTRICTS_DETAILED.map((d) => ({ en: d.en, te: d.te, state: "AP" as const })));
    }
    if (region === "ALL" || region === "NRI") {
      list.push(...NRI_COUNTRIES.map((c) => ({ en: c.en, te: c.te, state: "NRI" as const })));
    }
    return list.sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));
  }, [region]);

  const filteredDistricts = useMemo(() => {
    const q = districtQuery.trim().toLowerCase();
    if (!q) return districtOptions;
    return districtOptions.filter((d) => {
      const place = regionLabel(d.state, te).toLowerCase();
      return d.en.toLowerCase().includes(q) || (te && d.te.toLowerCase().includes(q)) || place.includes(q);
    });
  }, [districtOptions, districtQuery, te]);

  function age(which: "min" | "max", value: number) {
    const cross = which === "min" ? value > maxAge : value < minAge;
    setAdjusted(cross);
    if (which === "min") { setMinAge(value); if (cross) setMaxAge(value); }
    else { setMaxAge(value); if (cross) setMinAge(value); }
  }
  function height(which: "min" | "max", value: string) {
    const other = which === "min" ? maxHeight : minHeight;
    const cross = !!value && !!other && (which === "min" ? HEIGHTS.indexOf(value) > HEIGHTS.indexOf(other) : HEIGHTS.indexOf(value) < HEIGHTS.indexOf(other));
    setAdjusted(cross);
    if (which === "min") { setMinHeight(value); if (cross) setMaxHeight(value); }
    else { setMaxHeight(value); if (cross) setMinHeight(value); }
  }

  function chooseRegion(next: Region) {
    setRegion(next);
    setDistrict("");
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const q = new URLSearchParams();
    q.set("gender", gender);
    if (minAge !== 18 || maxAge !== 60) { q.set("age_min", String(minAge)); q.set("age_max", String(maxAge)); }
    if (minHeight) q.set("height_min", minHeight);
    if (maxHeight) q.set("height_max", maxHeight);
    if (caste) q.set("caste", caste);
    if (region === "TS" || region === "AP") q.set("state", region);
    if (district) q.set(region === "NRI" ? "country" : "district", district);
    if (region === "NRI") q.set("nri_only", "true");
    router.push(`/matches?${q.toString()}`);
  }

  function selectQuickChip(chipLabel: string) {
    if (chipLabel === "Housewife") {
      setGender("Bride");
      router.push("/matches?gender=Bride&job=Housewife%20%2F%20Homemaker%20(%E0%B0%97%E0%B1%83%E0%B0%B9%E0%B0%BF%E0%B0%A3%E0%B0%BF)");
    } else if (chipLabel === "Software") {
      router.push("/matches?job=Software%20%2F%20IT%20%2F%20Tech");
    } else if (chipLabel === "Govt") {
      router.push("/matches?job=Govt%20%2F%20PSU");
    } else if (chipLabel === "Second Marriage") {
      router.push("/second-marriage");
    } else if (chipLabel === "NRI") {
      chooseRegion("NRI");
      setCaste("");
    } else {
      setCaste(chipLabel);
    }
  }

  const ages = Array.from({ length: 43 }, (_, i) => i + 18);
  const anyOption = te ? "ఏదైనా" : "Any";
  const casteLabel = te ? "కులం / సమాజం" : "Community";
  const selectedCaste = caste ? (te && CASTE_TELUGU[caste] ? CASTE_TELUGU[caste] : caste) : (te ? "అన్ని సమాజాలు" : "All communities");
  const selectedDistrict = district ? (te && DISTRICT_TELUGU[district] ? DISTRICT_TELUGU[district] : district) : (te ? "అన్ని జిల్లాలు" : "All districts");
  const chips = QUICK_CHIPS.filter((chip) => !(gender === "Groom" && chip.label === "Housewife"));

  return <section className="home-search-card" aria-label={te ? "ప్రొఫైల్ వెతుకుడు" : "Profile search"}>
    <div className="home-search-card__heading"><span><SlidersHorizontal size={18} aria-hidden="true"/></span><div><p>{te ? "మీ ఎంపికతో మొదలు పెట్టండి" : "A good place to start"}</p><h2>{te ? "మీకు నచ్చే సంబంధాన్ని వెతకండి" : "Find your kind of person"}</h2></div></div>
    {/* THE FORM SUBMITS NATIVELY BEFORE HYDRATION.
        Without an action and a method, a tap on the submit button before the
        client tree takes over submits the form to its own address with an empty
        query - the browser reloads /, the app redirects, and the search never
        happens. That is the first-tap defect, measured on live f1a84cf7 with the
        script set held 1500 ms: /?cb=... then /? then /, while a click on the h1
        leaves the URL alone.
        The locale twin is resolved here, at render time, because the locale is
        already known when this renders: the served Telugu page carries action
        "/matches" and the served English page "/en/matches". No inline script is
        owed, because a static attribute is enough when the page knows its own
        language. The hydrated path still calls preventDefault and pushes the
        query itself, so this only decides what a pre-hydration tap does. */}
    <form onSubmit={submit} action={te ? "/matches" : "/en/matches"} method="get" role="search" aria-label={te ? "ప్రొఫైల్ వెతుకుడు" : "Profile search"}>
      {/* The bride/groom choice is a pair of buttons, so it has no field of its
          own; a native submit would drop it. This carries the rendered default
          so a pre-hydration tap searches for what the card is showing. */}
      <input type="hidden" name="gender" value={gender} />

      <div className="home-search-card__who" role="group" aria-label={te ? "వధువు లేదా వరుడు" : "Bride or Groom"}>
        <span className="home-search-card__label">{te ? "మీరు వెతికేది" : "Looking for"}</span>
        <div>
          {([{ v: "Bride", te: "వధువు", en: "Bride" }, { v: "Groom", te: "వరుడు", en: "Groom" }] as const).map((option) => (
            <button key={option.v} type="button" aria-pressed={gender === option.v} onClick={() => setGender(option.v)}>
              <Users size={16} aria-hidden="true" />
              <span>{te ? option.te : option.en}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="home-search-card__caste" ref={casteRef}>
        <span className="home-search-card__label" id="home-caste-label">{casteLabel}</span>
        <button type="button" className="home-search-card__picker" aria-expanded={casteOpen} aria-haspopup="listbox" aria-labelledby="home-caste-label home-caste-value" onClick={() => setCasteOpen(!casteOpen)}>
          <span id="home-caste-value">{selectedCaste}</span>
        </button>
        {casteOpen && (
          <div className="home-search-card__popover">
            <input
              type="text"
              /* A search box for the open list, not a field of the search: it has no
                 name on purpose, so what is typed here never becomes a query parameter. */
              data-form-ui="true"
              aria-label={te ? "కులం లేదా ఉపకులం వెతకండి" : "Search communities or sub-communities"}
              placeholder={te ? "కులం లేదా ఉపకులం వెతకండి" : "Search communities or sub-communities"}
              value={casteQuery}
              onChange={(event) => setCasteQuery(event.target.value)}
              ref={casteInputRef}
            />
            <div className="home-search-card__options" role="listbox" aria-label={casteLabel}>
              <button type="button" role="option" aria-selected={caste === ""} onClick={() => { setCaste(""); setCasteOpen(false); setCasteQuery(""); }}>
                <span>{te ? "అన్ని సమాజాలు" : "All communities"}</span>
              </button>
              {filteredCastes.map((name) => (
                <button key={name} type="button" role="option" aria-selected={caste === name} onClick={() => { setCaste(name); setCasteOpen(false); setCasteQuery(""); }}>
                  <span>{name}</span>
                  {te && CASTE_TELUGU[name] && <span className="home-search-card__hint">{CASTE_TELUGU[name]}</span>}
                </button>
              ))}
              {filteredCastes.length === 0 && <p className="home-search-card__empty">{te ? "ఫలితాలు లేవు" : "No matches found"}</p>}
            </div>
          </div>
        )}
      </div>

      <fieldset className="home-search-card__range home-search-card__range--age"><legend>{te ? "వయస్సు" : "Age"}</legend><div>
        <label>{te ? "కనిష్ఠ వయస్సు" : "Min Age"}<select name="age_min" aria-label={te ? "కనిష్ఠ వయస్సు" : "Min Age"} value={minAge} onChange={(event) => age("min", +event.target.value)}>{ages.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
        <label>{te ? "గరిష్ఠ వయస్సు" : "Max Age"}<select name="age_max" aria-label={te ? "గరిష్ఠ వయస్సు" : "Max Age"} value={maxAge} onChange={(event) => age("max", +event.target.value)}>{ages.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
      </div></fieldset>

      <fieldset className="home-search-card__range home-search-card__range--height"><legend>{te ? "ఎత్తు" : "Height"} <span>{te ? "ఐచ్ఛికం" : "Optional"}</span></legend><div>
        <label>{te ? "కనిష్ఠ ఎత్తు" : "Min Height"}<select name="height_min" aria-label={te ? "కనిష్ఠ ఎత్తు" : "Min Height"} value={minHeight} onChange={(event) => height("min", event.target.value)}><option value="">{anyOption}</option>{HEIGHTS.map((value) => <option key={value} value={value}>{heightLabel(value, te)}</option>)}</select></label>
        <label>{te ? "గరిష్ఠ ఎత్తు" : "Max Height"}<select name="height_max" aria-label={te ? "గరిష్ఠ ఎత్తు" : "Max Height"} value={maxHeight} onChange={(event) => height("max", event.target.value)}><option value="">{anyOption}</option>{HEIGHTS.map((value) => <option key={value} value={value}>{heightLabel(value, te)}</option>)}</select></label>
      </div></fieldset>

      <div className="home-search-card__place">
        <span className="home-search-card__label"><MapPin size={14} aria-hidden="true" />{te ? "ప్రదేశం" : "Place"}</span>
        <select name="state" aria-label={te ? "ప్రదేశం" : "Place"} value={region === "ALL" ? "" : region} onChange={(event) => chooseRegion((event.target.value || "ALL") as Region)}>
          <option value="">{te ? "అన్ని ప్రదేశాలు" : "Any place"}</option>
          <option value="TS">{te ? "తెలంగాణ" : "Telangana"}</option>
          <option value="AP">{te ? "ఆంధ్రప్రదేశ్" : "Andhra Pradesh"}</option>
          <option value="NRI">NRI</option>
        </select>
      </div>

      <div className="home-search-card__district" ref={districtRef}>
        <span className="home-search-card__label" id="home-district-label">{te ? "జిల్లా లేదా నగరం" : "District or city"}</span>
        <button type="button" className="home-search-card__picker" aria-expanded={districtOpen} aria-haspopup="listbox" aria-labelledby="home-district-label home-district-value" onClick={() => setDistrictOpen(!districtOpen)}>
          <span id="home-district-value">{selectedDistrict}</span>
        </button>
        {districtOpen && (
          <div className="home-search-card__popover">
            <input
              type="text"
              data-form-ui="true"
              aria-label={te ? "జిల్లా పేరు టైప్ చేయండి" : "Search district / city"}
              placeholder={te ? "జిల్లా పేరు టైప్ చేయండి" : "Search district / city"}
              value={districtQuery}
              onChange={(event) => setDistrictQuery(event.target.value)}
              ref={districtInputRef}
            />
            <div className="home-search-card__options" role="listbox" aria-label={te ? "జిల్లా లేదా నగరం" : "District or city"}>
              <button type="button" role="option" aria-selected={district === ""} onClick={() => { setDistrict(""); setDistrictOpen(false); setDistrictQuery(""); }}>
                <span>{te ? "అన్ని జిల్లాలు" : "All districts"}</span>
              </button>
              {filteredDistricts.map((option) => (
                <button key={option.en} type="button" role="option" aria-selected={district === option.en} onClick={() => { setDistrict(option.en); setDistrictOpen(false); setDistrictQuery(""); }}>
                  <span>{te ? option.te : option.en}</span>
                  <span className="home-search-card__hint">{regionLabel(option.state, te)}</span>
                </button>
              ))}
              {filteredDistricts.length === 0 && <p className="home-search-card__empty">{te ? "ఫలితాలు లేవు" : "No districts found"}</p>}
            </div>
          </div>
        )}
      </div>

      <button className="home-search-card__submit" type="submit"><Search size={17} aria-hidden="true"/>{te ? "సంబంధాలు చూడండి" : "Find profiles"}</button>

      {adjusted && <p className="home-search-card__adjusted" role="status">{te ? "కనిష్ఠ పరిమితి గరిష్ఠ పరిమితి కంటే ఎక్కువగా ఉండకూడదు. రెండింటినీ మీరు ఎంచుకున్న విలువకు మార్చాం." : "Min cannot be higher than Max. Both now use the selected value."}</p>}

      <p className="home-search-card__free"><BadgeCheck size={15} aria-hidden="true"/><span>{te ? "మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం" : "First 3 interest requests free"}</span></p>
    </form>

    <div className="home-search-card__chips">
      <span className="home-search-card__chips-label">{te ? "త్వరిత ఎంపిక" : "Quick filter"}</span>
      {chips.map((chip) => (
        <button key={chip.label} type="button" onClick={() => selectQuickChip(chip.label)} aria-pressed={caste === chip.label || (chip.label === "NRI" && region === "NRI")}>
          {te ? chip.te : chip.label}
        </button>
      ))}
    </div>

    <p className="home-search-card__safety"><ShieldCheck size={15} aria-hidden="true"/><span>{te ? "వారు అంగీకరించిన తర్వాతే సంప్రదింపు వివరాలు కనిపిస్తాయి. సభ్యుని వివరాలను మీరూ సరిచూసుకోండి." : "Contact details appear after they accept. Check profile details yourself."} <Link href="/safety">{te?"భద్రతా సూచనలు":"Safety tips"}</Link></span></p>
  </section>;
}

import {useLocaleRouter} from "@/lib/locale-navigation";
