import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cmsTitleHasBrand } from "@/lib/cms-title";
import { serverRead } from "@/lib/server-read.mjs";

const SITE = process.env.SITE_URL || "https://manavivaha.in";
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

async function originalMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const safeSlug = encodeURIComponent(slug || "");
  const canonical = `${SITE}/p/${safeSlug}`;
  try {
    const res = await serverRead(`${BACKEND}/api/cms/pages/${safeSlug}`);
    if (res.ok) {
      const data = await res.json();
      const page = data?.page;
      if (page?.title_en || page?.title_te) {
        const title = page.title_en || page.title_te;
        const description = String(page.body_en || page.body_te || "")
          .replace(/<[^>]*>/g, " ")
          .replace(/\s+/g, " ")
          .trim()
          .slice(0, 155) || "Information guide published on Mana Vivaha.";
        return {
          title: cmsTitleHasBrand(title) ? { absolute: title } : title,
          description,
          alternates: { canonical },
          openGraph: { title, description, url: canonical, type: "article" },
        };
      }
    }
  } catch {
    /* backend offline during build */
  }
  return {
    title: "Information Guide",
    description: "Editorial and community information published on Mana Vivaha.",
    alternates: { canonical },
  };
}

/**
 * The CMS page renders in the browser, so the shell answers 200 for every slug.
 * Ask the backend once, server-side, and turn "this page does not exist" into a
 * real 404 status while the not-found page still renders. A backend that is
 * unreachable or answers anything else leaves the page as it is: an outage must
 * not look like a missing page. A backend that never answers is the same case on a
 * deadline (lib/server-read.mjs) - "unknown", so the page renders rather than waits.
 */
export async function pageState(slug: string): Promise<"missing" | "present" | "unknown"> {
  try {
    const res = await serverRead(`${BACKEND}/api/cms/pages/${encodeURIComponent(slug)}`);
    if (res.status === 404) return "missing";
    if (res.ok) return "present";
    return "unknown";
  } catch {
    return "unknown";
  }
}

export default async function CmsSlugLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  if ((await pageState(String(slug || ""))) === "missing") notFound();
  return <>{children}</>;
}

import {translateMetadata} from "@/lib/locale-metadata";
export async function generateMetadata({params}:{params:Promise<{slug:string}>}){
  const p=await params;
  // A slug the backend says does not exist renders the not-found boundary. This branch
  // sets the title and drops the canonical and declares NO robots directive: the
  // response is a 404 and Next emits "noindex" for it, so a second declaration here was
  // a duplicate tag. The shell no longer declares index/follow either, so there is
  // nothing left for a 404 to contradict.
  if ((await pageState(String(p.slug || ""))) === "missing") {
    return translateMetadata({title:"పేజీ కనబడలేదు", alternates:{canonical:null}}, "/p/"+encodeURIComponent(p.slug), "te");
  }
  return translateMetadata(await originalMetadata({params:Promise.resolve(p)}),"/p/"+encodeURIComponent(p.slug),"te");
}
