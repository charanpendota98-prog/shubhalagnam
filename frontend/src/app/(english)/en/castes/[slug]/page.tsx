import Page from "@/app/(telugu)/castes/[slug]/page";
import { buildCasteMetadata } from "@/lib/caste-metadata";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return buildCasteMetadata(slug, "en");
}

export default Page;
