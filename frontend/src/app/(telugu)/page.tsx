import Home from "./home-client";
import {localeMetadata} from "@/lib/locale-metadata";
import HomeHeroPreload from "@/components/HomeHeroPreload";
export const metadata=localeMetadata("/","te");
// The vendor section has an honest empty state and it is in the bytes - as the DEFAULT, not as
// a fallback. There is no server read here any more: a read of /api/vendors at build time baked
// whichever of three states the backend answered with (empty / listings / failed) into the
// static HTML, so two builds of one commit could differ. The shell now always carries the empty
// state and its copy, and the browser replaces it with real listings when a read succeeds.

export default function Page() {
  return (
    <>
      {/* The hero still is the LCP element on this route and the parser finds it 143-215 ms after
          the async script set has taken the link, then spends 3.5-3.7 s of a 4.7 s load waiting
          behind it. These two links put the same request in the head at high priority without
          changing what loads, only when. Media-scoped exactly as the <picture> source below is,
          so a phone can only ever preload the phone file and a desktop only the desktop file. */}
      <HomeHeroPreload />
      <Home />
    </>
  );
}
