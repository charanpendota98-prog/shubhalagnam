import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cmsTitleHasBrand } from "@/lib/cms-title";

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
    const res = await fetch(`${BACKEND}/api/cms/pages/${safeSlug}`, { next: { revalidate: 300 } });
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
 * not look like a missing page.
 */
async function pageState(slug: string): Promise<"missing" | "present" | "unknown"> {
  try {
    const res = await fetch(`${BACKEND}/api/cms/pages/${encodeURIComponent(slug)}`, {
      next: { revalidate: 300 },
    });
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
  // A slug the backend says does not exist renders the not-found boundary, so this
  // page's own robots tag must agree with it. Without this the shell shipped the
  // layout's "index, follow" next to the boundary's "noindex": two directives that
  // disagree on a 404, which is the one place they must not.
  if ((await pageState(String(p.slug || ""))) === "missing") {
    return translateMetadata({title:"పేజీ కనబడలేదు", robots:{index:false, follow:false}, alternates:{canonical:null}}, "/p/"+encodeURIComponent(p.slug), "te");
  }
  return translateMetadata(await originalMetadata({params:Promise.resolve(p)}),"/p/"+encodeURIComponent(p.slug),"te");
}
