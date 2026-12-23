import Home from "./home-client";
import { HOME_HERO_SCENE, WEDDING_SCENES } from "@/lib/wedding-scenes";
import {localeMetadata} from "@/lib/locale-metadata";
export const metadata=localeMetadata("/","te");
// The vendor section has an honest empty state and it is in the bytes - as the DEFAULT, not as
// a fallback. There is no server read here any more: a read of /api/vendors at build time baked
// whichever of three states the backend answered with (empty / listings / failed) into the
// static HTML, so two builds of one commit could differ. The shell now always carries the empty
// state and its copy, and the browser replaces it with real listings when a read succeeds.
const HERO = WEDDING_SCENES[HOME_HERO_SCENE];

export default function Page() {
  return (
    <>
      {/* The hero still is the LCP element on this route. Asking for it in the head at high
          priority is what stops it queueing behind the page's script: measured at 390x844 DPR2
          on 1.6 Mbps / 150 ms / 4x CPU, with the document held 1,100 ms so discovery matches
          production, LCP median 4,934 -> 4,466 ms over n=10 per arm and the still's own
          completion 4,639 -> 3,966 ms. It changes nothing about what loads, only when.
          The two links are media-scoped exactly as the <picture> source is, so a phone can only
          ever preload the phone file and a desktop only the desktop file. */}
      <link rel="preload" as="image" href={HERO.srcPhone ?? HERO.src} fetchPriority="high" media="(max-width: 767px)" />
      <link rel="preload" as="image" href={HERO.src} fetchPriority="high" media="(min-width: 768px)" />
      <Home />
    </>
  );
}
