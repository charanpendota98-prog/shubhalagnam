"""
MANA VIVAHA — SOCIAL PREVIEW / OG IMAGE ENGINE 🖼️
=================================================
WhatsApp / Telegram / Facebook lo link pampinappudu profile/page preview kanipistundi.
External platforms control their own rendering and delivery; no click-through claim is made.

Ee module 2 active image types generate chestundi (Pillow, DejaVu fonts — English text, because
Telugu font server lo install kaakapote boxes vasthayi; HTML pages lo Telugu perfect ga vastundi):

  1. `og_profile_png(user)` — profile link preview (1200x630): name, ID, age, caste, job, district
  2. `og_generic_png(title, sub)` — site/caste/SEO page preview

The former Porutham share-image helper is intentionally retired and always
returns no file; a limited star-only reference must not become a shareable
horoscope claim.

Files `PREVIEW_DIR` (default /tmp/previews) lo save avutayi → main.py static mount chestundi.
"""
from __future__ import annotations

import os
from typing import Dict, Optional

try:
    from PIL import Image, ImageDraw, ImageFilter
    PIL_OK = True
except Exception:
    PIL_OK = False

PREVIEW_DIR = os.getenv("PREVIEW_DIR", "/tmp/previews")
MAROON = (122, 12, 46)
MAROON_DARK = (92, 8, 34)
GOLD = (212, 175, 55)
CREAM = (255, 248, 231)
WHITE = (255, 255, 255)
INK = (43, 43, 43)


def _font(size: int, bold: bool = False):
    if not PIL_OK:
        return None
    try:
        from card_pro import F
        return F(size, bold=bold)
    except Exception:
        from PIL import ImageFont
        path = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            return ImageFont.load_default()


def _fit(draw, text: str, font, max_w: int) -> str:
    text = str(text or "")
    if not font or draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def _brand_bar(draw, W: int, H: int, label: str = "MANA VIVAHA • TELUGU MATRIMONY",
               img: "Image.Image" = None) -> None:
    """💍 R13 — brand bar: kotha marriage logo + మన వివాహ (Telugu peru neat ga)."""
    draw.rectangle([0, H - 74, W, H], fill=MAROON_DARK)
    x = 50
    if img is not None:
        try:
            _lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand", "logo-square-256.png")
            if os.path.exists(_lp):
                _lg = Image.open(_lp).convert("RGBA").resize((46, 46), Image.LANCZOS)
                img.paste(_lg, (50, H - 60), _lg.split()[3])
                x = 112
        except Exception:
            x = 50
    # The Telugu brand name needs a font that can draw it. Where the box has none,
    # this drew a row of empty boxes on every generated card, so fall back to the
    # Latin name rather than tofu.
    _te_font = telugu_font(26)
    draw.text((x, H - 52), "మన వివాహ" if _te_font else "MANA VIVAHA",
              font=_te_font or _font(26, True), fill=GOLD)
    draw.text((x + 170, H - 48), label, font=_font(16), fill=(240, 224, 190))
    draw.text((W - 340, H - 52), "manavivaha.in", font=_font(22), fill=CREAM)


def og_profile_png(user: Dict, out_path: Optional[str] = None) -> Optional[str]:
    """Profile link preview — WhatsApp/Telegram/FB లో ee image కనిపిస్తుంది."""
    if not PIL_OK:
        return None
    u = user or {}
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), MAROON)
    d = ImageDraw.Draw(img)
    # subtle gradient blocks
    for i in range(0, H, 6):
        shade = int(122 - (i / H) * 34)
        d.rectangle([0, i, W, i + 6], fill=(shade, 12, 46))
    d.rectangle([0, 0, 14, H], fill=GOLD)

    tsap = str(u.get("tsap_id") or "").strip()
    if not tsap:
        return None
    name = _fit(d, u.get("full_name") or "Profile", _font(56, True), 900)
    d.text((60, 70), name, font=_font(56, True), fill=WHITE)
    d.text((60, 146), "%s  |  %s yrs  |  %s" % (tsap, u.get("age", "—"), u.get("gender", "")),
           font=_font(26, True), fill=GOLD)

    rows = [
        ("Caste", "%s%s" % (u.get("caste", "—"), (" / " + u["sub_caste"]) if u.get("sub_caste") else "")),
        ("Education", "%s %s" % (u.get("education", "—"), u.get("education_detail", ""))),
        ("Profession", "%s %s" % (u.get("job", "—"), ("@ " + u["company"]) if u.get("company") else "")),
        ("Location", "%s, %s" % (u.get("district") or "—", u.get("state") or "—")),
        ("Star / రాశి", "%s / %s" % (u.get("star", "—"), u.get("rasi", "—"))),
        ("Family", "%s • %s" % (u.get("family_type", "—"), u.get("family_status", "—"))),
    ]
    y = 216
    for label, val in rows:
        d.text((60, y), "%-13s" % (label + ":"), font=_font(24, True), fill=(245, 220, 150))
        d.text((300, y), _fit(d, val, _font(26), 780), font=_font(26), fill=WHITE)
        y += 46

    verification_label = ("GOVT ID REVIEWED" if u.get("id_verified") else
                          "PHOTO REVIEWED" if u.get("selfie_verified") or u.get("photo_status") == "approved" else
                          "PHONE OTP VERIFIED" if u.get("phone_verified") else "")
    if verification_label:
        d.rounded_rectangle([60, y + 10, 420, y + 62], radius=26, fill=(16, 122, 74))
        d.text((84, y + 24), verification_label, font=_font(24, True), fill=WHITE)
    d.rounded_rectangle([W - 520, y + 10, W - 60, y + 62], radius=26, fill=GOLD)
    d.text((W - 500, y + 24), "Details + Interest: manavivaha.in", font=_font(22, True), fill=MAROON)

    _brand_bar(d, W, H, img=img)
    out_path = out_path or os.path.join(PREVIEW_DIR, "profile-%s.png" % tsap)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def og_porutham_png(bride: Dict, groom: Dict, result: Dict, out_path: Optional[str] = None) -> Optional[str]:
    """Retired fail-closed helper.

    Shareable Porutham artwork could turn a limited star-only rule table into a
    misleading horoscope result.  The public route is retired and this legacy
    helper intentionally creates no file, even when a caller supplies a crafted
    ``available`` payload.
    """
    return None


_TELUGU_FONT_CANDIDATES = (
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "fixtures", "fonts", "NotoSansTelugu-Bold.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-CondensedThin.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
)


def telugu_font(size: int):
    """A font that can actually draw Telugu, or None.

    Every preview helper here was written for English because a server without a
    Telugu font draws boxes instead of letters, and a card full of boxes is worse
    than an English card. Callers must check for None and fall back rather than
    print tofu.
    """
    if not PIL_OK:
        return None
    for path in _TELUGU_FONT_CANDIDATES:
        try:
            if os.path.exists(path):
                from PIL import ImageFont
                return ImageFont.truetype(path, size)
        except Exception:
            continue
    return None


def og_caste_png(title_te: str, subtitle: str, out_path: Optional[str] = None,
                 name: str = "caste") -> Optional[str]:
    """Community page preview (1200x630): the community's own name in Telugu.

    Returns None when this server has no font that can draw Telugu, so the caller
    answers with the English/site card instead of a card full of empty boxes.
    """
    if not PIL_OK:
        return None
    te_font = telugu_font(54)
    if te_font is None:
        return None
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), MAROON)
    d = ImageDraw.Draw(img)
    for i in range(0, H, 6):
        shade = int(122 - (i / H) * 34)
        d.rectangle([0, i, W, i + 6], fill=(shade, 12, 46))
    d.rectangle([0, 0, 14, H], fill=GOLD)
    d.text((60, 120), _fit(d, title_te, te_font, 1040), font=te_font, fill=WHITE)
    d.text((60, 226), _fit(d, subtitle, _font(28), 1040), font=_font(28), fill=GOLD)
    d.rounded_rectangle([60, 420, 620, 480], radius=26, fill=GOLD)
    d.text((84, 436), "manavivaha.in — Telugu matrimony", font=_font(22, True), fill=MAROON)
    _brand_bar(d, W, H, label="MANA VIVAHA • COMMUNITY", img=img)
    out_path = out_path or os.path.join(PREVIEW_DIR, "caste-%s.png" % name)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def og_vendor_png(vendor: Dict, out_path: Optional[str] = None,
                  photo_path: Optional[str] = None) -> Optional[str]:
    """Vendor listing link preview (1200x630): the vendor's own name, what they do, where.

    A vendor's listing is shared by the vendor themselves into the WhatsApp groups
    where bookings are actually made, so the card names the business instead of the
    site. The photo is optional and only ever a file this server already holds
    (``photo_path`` resolved by the caller from a same-site media path); a vendor
    whose photo is a remote URL gets the text card rather than this process fetching
    an arbitrary address on their behalf.
    """
    if not PIL_OK:
        return None
    v = vendor or {}
    name = str(v.get("business_name") or "").strip()
    if not name:
        return None
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), MAROON)
    d = ImageDraw.Draw(img)
    for i in range(0, H, 6):
        shade = int(122 - (i / H) * 34)
        d.rectangle([0, i, W, i + 6], fill=(shade, 12, 46))
    d.rectangle([0, 0, 14, H], fill=GOLD)

    text_x, text_w = 60, 1040
    if photo_path and os.path.exists(photo_path):
        try:
            ph = Image.open(photo_path).convert("RGB")
            side = 430
            ph = ph.resize((side, side), Image.LANCZOS)
            img.paste(ph, (W - side - 60, 100))
            d.rectangle([W - side - 60, 100, W - 60, 100 + side], outline=GOLD, width=6)
            text_w = W - side - 60 - 60 - 40
        except Exception:
            pass

    d.text((text_x, 110), _fit(d, name, _font(54, True), text_w), font=_font(54, True), fill=WHITE)
    category = str(v.get("category_en") or v.get("category_te") or v.get("category") or "").strip()
    if category:
        d.text((text_x, 190), _fit(d, category, _font(32, True), text_w), font=_font(32, True), fill=GOLD)
    place = ", ".join([x for x in (str(v.get("city") or "").strip(),
                                   str(v.get("district") or "").strip()) if x])
    if place:
        d.text((text_x, 250), _fit(d, place, _font(30), text_w), font=_font(30), fill=CREAM)
    about = str(v.get("about") or "").strip()
    if about:
        d.text((text_x, 320), _fit(d, about, _font(26), text_w), font=_font(26), fill=(238, 226, 205))
    d.rounded_rectangle([text_x, 440, text_x + 560, 500], radius=26, fill=GOLD)
    d.text((text_x + 24, 456), "Wedding vendor • manavivaha.in", font=_font(22, True), fill=MAROON)
    _brand_bar(d, W, H, label="MANA VIVAHA • VENDOR DIRECTORY", img=img)
    safe = "".join(ch for ch in name.lower() if ch.isalnum() or ch in "-_")[:40] or "vendor"
    out_path = out_path or os.path.join(PREVIEW_DIR, "vendor-%s.png" % safe)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def og_generic_png(title: str, subtitle: str, out_path: Optional[str] = None, name: str = "site") -> Optional[str]:
    """Site / caste / SEO page preview (WhatsApp group లో link pampinappudu)."""
    if not PIL_OK:
        return None
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), MAROON)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=GOLD)
    d.text((60, 120), _fit(d, title, _font(52, True), 1040), font=_font(52, True), fill=WHITE)
    d.text((60, 230), _fit(d, subtitle, _font(28), 1040), font=_font(28), fill=GOLD)
    d.rounded_rectangle([60, 420, 620, 480], radius=26, fill=GOLD)
    d.text((84, 436), "manavivaha.in — FREE గా register చెయ్యండి", font=_font(22, True), fill=MAROON)
    _brand_bar(d, W, H, img=img)
    out_path = out_path or os.path.join(PREVIEW_DIR, "og-%s.png" % name)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path
