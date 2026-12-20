import type { Metadata } from "next";
import { profileState } from "@/app/(telugu)/search/[id]/page";

/* The status is right and Next already emits noindex for a 404, but an empty metadata
   object left the tab reading the site's home title, which looks like a working page to
   anyone who does not read the body. A page's own generateMetadata is discarded when the
   page throws notFound(), so the check lives here in the layout. */
export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const p = await params;
  if ((await profileState(String(p.id || "").toUpperCase())) === "missing") return { title: "Page not found" };
  return {};
}

export default function NotFindable({ children }: { children: React.ReactNode }) {
  /* The 404 STATUS comes from src/proxy.ts, not from a throw here: a notFound() in this
     layout serves the framework's bare error document (no lang, no header), which is the
     defect this route is being fixed for. */
  return <>{children}</>;
}
