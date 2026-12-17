import DirectorySeo from "@/components/DirectorySeo";
import BureauPageClient from "./page-client";

export default function BureauPage({lang = "te"}: {lang?: "te" | "en"}) {
  return (
    <>
      <DirectorySeo path="/bureau" lang={lang} />
      <BureauPageClient />
    </>
  );
}
