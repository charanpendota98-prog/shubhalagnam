import Home from "@/app/(telugu)/home-client";
import {localeMetadata} from "@/lib/locale-metadata";
import HomeHeroPreload from "@/components/HomeHeroPreload";
export const metadata=localeMetadata("/","en");
// Same section, same honest empty state, same reason: it is in the bytes, as the default the
// shell always renders. No server read: the browser replaces the empty state with listings.

export default function Page() {
  return (
    <>
      {/* Same still, same priority, same reason as the Telugu home. */}
      <HomeHeroPreload />
      <Home />
    </>
  );
}
