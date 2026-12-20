/** 404 — English. Server component: see components/NotFoundPanel.tsx for why that matters. */
import NotFoundPanel from "@/components/NotFoundPanel";
import "@/components/private-fallback.css";
import "@/app/(telugu)/resilience.css";

export default function NotFound() {
  return <NotFoundPanel lang="en" />;
}
