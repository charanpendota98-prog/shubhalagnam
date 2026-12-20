/** 404 — Telugu. Server component: see components/NotFoundPanel.tsx for why that matters. */
import NotFoundPanel from "@/components/NotFoundPanel";
import "@/components/private-fallback.css";
import "./resilience.css";

export default function NotFound() {
  return <NotFoundPanel lang="te" />;
}
