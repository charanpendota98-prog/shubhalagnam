import Page, {generateMetadata as originalMetadata} from "@/app/(telugu)/org/[slug]/page";
import {translateMetadata} from "@/lib/locale-metadata";

const EN_TITLE = "Community Portal";
const EN_DESCRIPTION =
  "Curated community organization portal displaying approved public profile summaries while keeping contact details strictly owner-controlled.";

export async function generateMetadata({params}:{params:Promise<{slug:string}>}) {
  const {slug} = await params;
  const localized = translateMetadata(
    await originalMetadata({params:Promise.resolve({slug})}),
    "/org/"+encodeURIComponent(slug),
    "en",
  );
  // The concrete slug is not a key in the localized copy map, so translateMetadata
  // hands back the Telugu original. The English route states its own copy here.
  return {
    ...localized,
    title: {absolute: EN_TITLE},
    description: EN_DESCRIPTION,
    openGraph: {...localized.openGraph, title: EN_TITLE, description: EN_DESCRIPTION},
  };
}
export default Page;
