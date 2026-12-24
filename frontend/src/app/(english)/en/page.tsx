import Home from "@/app/(telugu)/home-client";
import {localeMetadata} from "@/lib/locale-metadata";
import { HOME_HERO_SCENE, WEDDING_SCENES } from "@/lib/wedding-scenes";
export const metadata=localeMetadata("/","en");
// Same section, same honest empty state, same reason: it is in the bytes, as the default the
// shell always renders. No server read: the browser replaces the empty state with listings.
const HERO = WEDDING_SCENES[HOME_HERO_SCENE];

export default function Page() {
  return (
    <>
      {/* Same still, same priority, same reason as the Telugu home. */}
      <link rel="preload" as="image" href={HERO.srcPhone ?? HERO.src} fetchPriority="high" media="(max-width: 767px)" />
      <link rel="preload" as="image" href={HERO.src} fetchPriority="high" media="(min-width: 768px)" />
      <Home />
    </>
  );
}
