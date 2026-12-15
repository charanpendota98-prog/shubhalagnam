import DirectorySeo from "@/components/DirectorySeo";
import CastesClient from "./castes-client";
import { FinalCta } from "@/components/HomeGrowth";

export default function CastesHub({lang = "te"}: {lang?: "te" | "en"}) {
  return (
    <>
      <DirectorySeo path="/castes" lang={lang} />
      <CastesClient />
      <FinalCta />
    </>
  );
}
