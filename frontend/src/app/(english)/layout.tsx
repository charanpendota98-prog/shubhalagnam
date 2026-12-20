import SiteShell from "@/components/StaticLocaleShell";
import { loadShareKitPrice } from "@/lib/share-kit-price.mjs";
export {metadata,viewport} from "@/components/StaticLocaleShell";
// The footer quotes the share kit price, so it is resolved here on the server and
// travels down as a prop: the price has to be in the bytes, not in a later fetch.
export default async function Layout({children}:{children:React.ReactNode}) {
  const shareKitPrice = await loadShareKitPrice();
  return <SiteShell initialLang="en" shareKitPrice={shareKitPrice}>{children}</SiteShell>;
}
