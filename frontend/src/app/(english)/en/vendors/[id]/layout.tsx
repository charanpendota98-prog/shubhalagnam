import { vendorState } from "@/app/(telugu)/vendors/[id]/layout";
import {generateMetadata as originalMetadata} from "@/app/(telugu)/vendors/[id]/layout";import {translateMetadata} from "@/lib/locale-metadata";
export async function generateMetadata(props:{params:Promise<{id:string}>}) {const p=await props.params;
  // Same check as the Telugu layout: a vendor id the API says does not exist gets a 404 and a
  // title that says so. Only a definitive 404 from the API counts; an outage stays unknown.
  if ((await vendorState(String(p.id||""))) === "missing") return {title:"Page not found"};
  return translateMetadata(await originalMetadata(props),"/vendors/"+encodeURIComponent(p.id),"en");}
export default function Layout({children}:{children:React.ReactNode}) {
  /* The 404 STATUS comes from src/proxy.ts, not from a throw here: a notFound() in this
     layout serves Next's bare framework error document (no lang attribute, no header), and
     that is the defect this route is being fixed for. The proxy answers 404 while the page
     renders the app's own document. */
  return <>{children}</>;
}
