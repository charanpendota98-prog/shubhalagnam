import SiteShell from "@/components/StaticLocaleShell";
import { loadShareKitPrice } from "@/lib/share-kit-price.mjs";
import { loadVendorsEmpty, vendorsDirectoryLinkable } from "@/lib/vendors-empty.mjs";
export {metadata,viewport} from "@/components/StaticLocaleShell";
// The footer quotes the share kit price, so it is resolved here on the server and
// travels down as a prop: the price has to be in the bytes, not in a later fetch.
export default async function Layout({children}:{children:React.ReactNode}) {
  const shareKitPrice = await loadShareKitPrice();
  /* Whether a real listing exists decides whether the nav and footer promote the
     directory. Resolved on the server so the answer is in the served bytes rather
     than appearing after a client fetch. */
  const vendorsListed = vendorsDirectoryLinkable(await loadVendorsEmpty());
  return <SiteShell initialLang="en" shareKitPrice={shareKitPrice} vendorsListed={vendorsListed}>{children}</SiteShell>;
}
