import DirectorySeo from "@/components/DirectorySeo";
import CastesClient from "./castes-client";
import { FinalCta } from "@/components/HomeGrowth";

export default function CastesHub({lang = "te", page = 1}: {lang?: "te" | "en"; page?: number}) {
  return (
    <>
      <DirectorySeo path="/castes" lang={lang} />
      <CastesClient page={page} />
      <FinalCta />
    </>
  );
}
