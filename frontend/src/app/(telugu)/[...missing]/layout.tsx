import type {Metadata} from "next";

// The boundary renders for an unmatched URL, and Next does not let a not-found file
// export metadata, so the served document kept the layout default title and the
// layout's "index, follow" next to Next's own noindex. This segment layout is the
// closest place metadata is honoured: it names the page and replaces the layout's
// robots. Both locales need their own copy, because the string is the page title.
export const metadata: Metadata = {title: "పేజీ కనబడలేదు", robots: {index: false, follow: false}, alternates: {canonical: null}};

export default function MissingLayout({children}:{children:React.ReactNode}) {return children;}
