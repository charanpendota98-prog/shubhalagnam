"use client";

import {usePathname} from "next/navigation";
import {HOME_HERO_SCENE, WEDDING_SCENES} from "@/lib/wedding-scenes";

const HERO = WEDDING_SCENES[HOME_HERO_SCENE];
const HOME_PATHS = new Set(["/", "/en"]);

/**
 * The hero still's preload links, rendered only while a home route is on screen.
 *
 * They lived inline in the two home page server components, which scoped them in the
 * prerendered HTML but not in document.head at runtime: after a client-side navigation
 * away from home the links stayed in head, so /register advertised a preload the
 * document never contained. The check makes the head agree with the bytes.
 */
export default function HomeHeroPreload() {
  const pathname = usePathname();
  if (!pathname || !HOME_PATHS.has(pathname)) return null;
  return (
    <>
      <link rel="preload" as="image" href={HERO.srcPhone ?? HERO.src} fetchPriority="high" media="(max-width: 767px)" />
      <link rel="preload" as="image" href={HERO.src} fetchPriority="high" media="(min-width: 768px)" />
    </>
  );
}
