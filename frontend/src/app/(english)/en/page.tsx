import Home from "@/app/(telugu)/home-client";
import { HOME_HERO_SCENE, WEDDING_SCENES } from "@/lib/wedding-scenes";
import {localeMetadata} from "@/lib/locale-metadata";
export const metadata=localeMetadata("/","en");
// Same section, same honest empty state, same reason: it is in the bytes, as the default the
// shell always renders. No server read: the browser replaces the empty state with listings.
const HERO = WEDDING_SCENES[HOME_HERO_SCENE];

export default function Page() {
  return (
    <>
      {/* Same still, same priority, same reason as the Telugu home: the hero is the LCP
          element and it must not queue behind the script. Media-scoped so each viewport
          preloads exactly the file its <picture> will choose. */}
      <link rel="preload" as="image" href={HERO.srcPhone ?? HERO.src} fetchPriority="high" media="(max-width: 767px)" />
      <link rel="preload" as="image" href={HERO.src} fetchPriority="high" media="(min-width: 768px)" />
      <Home />
    </>
  );
}
