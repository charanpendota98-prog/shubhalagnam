import SiteShell from "@/components/StaticLocaleShell";
export {metadata,viewport} from "@/components/StaticLocaleShell";
// No store read here any more. This layout is prerendered for every route in the locale, so
// anything it awaits is baked into all of them; a read that timed out at build time used to
// drop the share-kit price out of the footer of every page at once. The footer keeps the
// static label ("Vendor promo kits", true whatever the catalogue says) and the number arrives
// with the client, so the bytes do not depend on backend availability.
export default function Layout({children}:{children:React.ReactNode}) {
  return <SiteShell initialLang="en">{children}</SiteShell>;
}
