"use client";
import WeddingHeroMotion from "@/components/WeddingHeroMotion";
import Link from "@/components/LocaleLink";
import {useLang} from '@/lib/lang';
import HomeMatchSearch from '@/components/HomeMatchSearch';
import HeroBackdrop from '@/components/HeroBackdrop';
export default function WeddingPhotoHero(){const te=useLang().lang==='te';return <section className="wedding-editorial" aria-label={te?'మన వివాహ పరిచయ వేదిక':'Mana Vivaha matrimony introductions'}>
 <HeroBackdrop/>
 <div className="wedding-editorial__intro"><div className="wedding-editorial__edition" aria-hidden="true"><span>01 /</span><span>MANA VIVAHA</span></div><p className="wedding-eyebrow">MANA VIVAHA <span aria-hidden="true"> / </span> {te?'తెలుగు హృదయాల కోసం':'FOR TELUGU HEARTS'}</p><h1>{te?'రెండు మనసులు.':'Two hearts.'}<br/><span>{te?'ఒక అందమైన ఆరంభం.':'One beautiful beginning.'}</span></h1><p className="wedding-editorial__lead">{te?'మొదటి పరిచయం నుంచి మీ కుటుంబ ప్రయాణం వరకు. సభ్యులు ఇచ్చిన వివరాలను పరిశీలించండి; నచ్చితే ఆసక్తి తెలియజేయండి.':'Make room for a meaningful introduction. Review the details members share, then send an interest when you feel ready.'}</p><div className="wedding-editorial__actions"><Link className="wedding-primary" href="/register">{te?'ఉచిత ప్రొఫైల్ సృష్టించండి':'Create your free profile'} <span aria-hidden="true">↗</span></Link><Link className="wedding-text-link" href="/matches">{te?'సంబంధాలు చూడండి':'Explore profiles'} <span aria-hidden="true">→</span></Link></div><p className="wedding-editorial__terms">{te?'ఉచితంగా నమోదు చేసుకోండి · మొదటి 3 ఆసక్తి అభ్యర్థనలు ఉచితం':'Free registration · First 3 interest requests free'}</p><div className="wedding-editorial__principles"><span>{te?'మీ గోప్యత ఎంపికలు':'Your privacy choices'}</span><span>{te?'సభ్యుని అంగీకారం తర్వాత సంప్రదింపు వివరాలు':'Contact after owner acceptance'}</span></div></div>
 <WeddingHeroMotion/>
 <div className="wedding-editorial__search"><span className="wedding-editorial__search-number" aria-hidden="true">02</span><div><span className="wedding-eyebrow">{te?'మీ పరిచయ ప్రయాణం':'BEGIN YOUR SEARCH'}</span><p>{te?'మొదటి అడుగు, మీ ఎంపిక.':'Start with what matters to you.'}</p></div><HomeMatchSearch/></div>
 </section>}
