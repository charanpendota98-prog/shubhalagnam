"use client";

/**
 * Vendor category icons, owned by the frontend.
 *
 * The categories API carries a glyph field, but a glyph in data means the
 * presentation depends on whatever string a row happens to hold, and an emoji
 * renders as tofu on some devices. So the slug decides the icon here, and a slug
 * with no honest icon renders with no icon at all rather than falling back to the
 * row's glyph.
 */
import {
  Brush, Cake, Camera, Car, ClipboardList, Flower2, Gem, Gift, Landmark,
  Mail, Music, PenTool, Plane, Shirt, Sparkles, Tent, UserRound, UtensilsCrossed,
  Video, type LucideIcon,
} from "lucide-react";

const BY_SLUG: Record<string, LucideIcon> = {
  all: Sparkles,
  catering: UtensilsCrossed,
  photography: Camera,
  videography: Video,
  decorations: Flower2,
  banquet_hall: Landmark,
  tent_house: Tent,
  pandit: UserRound,
  jewellery: Gem,
  bridal_wear: Shirt,
  makeup: Brush,
  mehendi: PenTool,
  music_dj: Music,
  invitations: Mail,
  cars_travel: Car,
  wedding_planner: ClipboardList,
  bakery_cake: Cake,
  gifts_hampers: Gift,
  honeymoon_travel: Plane,
};

export function VendorCategoryIcon({ slug, className }: { slug?: string | null; className?: string }) {
  const Icon = slug ? BY_SLUG[String(slug).toLowerCase()] : undefined;
  if (!Icon) return null;
  return <Icon aria-hidden="true" className={className} />;
}

export function hasVendorCategoryIcon(slug?: string | null): boolean {
  return Boolean(slug && BY_SLUG[String(slug).toLowerCase()]);
}
