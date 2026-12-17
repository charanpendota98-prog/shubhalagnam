import type {Metadata} from "next";

// See the Telugu twin: the not-found boundary cannot export metadata, so this segment
// layout carries the served title and replaces the layout's "index, follow" with a
// noindex that agrees with the one Next adds for a 404.
export const metadata: Metadata = {title: "Page not found", robots: {index: false, follow: false}, alternates: {canonical: null}};

export default function MissingLayout({children}:{children:React.ReactNode}) {return children;}
