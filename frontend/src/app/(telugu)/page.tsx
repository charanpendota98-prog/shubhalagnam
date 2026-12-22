import Home from "./home-client";
import {localeMetadata} from "@/lib/locale-metadata";
export const metadata=localeMetadata("/","te");
// The vendor section has an honest empty state and it is in the bytes - as the DEFAULT, not as
// a fallback. There is no server read here any more: a read of /api/vendors at build time baked
// whichever of three states the backend answered with (empty / listings / failed) into the
// static HTML, so two builds of one commit could differ. The shell now always carries the empty
// state and its copy, and the browser replaces it with real listings when a read succeeds.
export default function Page() {
  return <Home />;
}
