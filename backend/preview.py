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

def _state_root() -> str:
    """The directory this process owns its own files in.

    /tmp is the wrong home for a cache the service must be able to replace: on
    2026-12-20 the service ran as manavivaha, /tmp/previews was owned by ubuntu,
    and chmod 1777 did not help because the sticky bit stops one user replacing
    another user's file. Every /api/og/* endpoint answered 500 until an operator
    changed the ownership by hand - and /tmp is tmpfs, so a reboot would undo it.
    """
    explicit = (os.getenv("MANA_VIVAHA_STATE_DIR") or os.getenv("MANA_VIVAHA_APP_STATE_DIR") or "").strip()
    if explicit:
        return explicit
    return os.path.join(os.path.expanduser("~"), ".manavivaha")


PREVIEW_DIR = (os.getenv("PREVIEW_DIR", "").strip()
               or os.path.join(_state_root(), "previews"))


def ensure_preview_dir() -> str:
    """Create the preview directory as this process, and return it.

    Called before every write, not only at startup: a directory that disappears
    (a tmpfs mount, a cleanup job) must be recreated rather than turning a card
    request into a 500.
    """
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    return PREVIEW_DIR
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


def _draw_text(draw, xy, text, fill, size: int, bold: bool = False) -> None:
    """Draw a string that may contain Telugu, one font per script run.

    card_pro.FT() returns the Telugu face for a string containing Telugu characters, but a
    mixed string then draws its Latin part with a font that has no Latin glyphs - boxes on
    the other half. draw_mixed() splits the string into script runs and draws each with the
    right face, which is what these cards need: the title, the call to action and the brand
    name are all mixed or Telugu. Falls back to the Latin path if card_pro cannot help, so
    a card still renders on a host with no Telugu font rather than failing.
    """
    try:
        from card_pro import draw_mixed
        draw_mixed(draw, xy, text, fill, size, bold=bold)
    except Exception:
        draw.text(xy, text, font=_font(size, bold), fill=fill)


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
    _draw_text(draw, (x, H - 52), "మన వివాహ", GOLD, 26, bold=True)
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
    _draw_text(d, (60, 70), name, WHITE, 56, bold=True)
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
        _draw_text(d, (300, y), _fit(d, val, _font(26), 780), WHITE, 26)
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
    if not out_path:
        ensure_preview_dir()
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


def og_generic_png(title: str, subtitle: str, out_path: Optional[str] = None, name: str = "site") -> Optional[str]:
    """Site / caste / SEO page preview (WhatsApp group లో link pampinappudu)."""
    if not PIL_OK:
        return None
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), MAROON)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=GOLD)
    _draw_text(d, (60, 120), _fit(d, title, _font(52, True), 1040), WHITE, 52, bold=True)
    _draw_text(d, (60, 230), _fit(d, subtitle, _font(28), 1040), GOLD, 28)
    d.rounded_rectangle([60, 420, 620, 480], radius=26, fill=GOLD)
    _draw_text(d, (84, 436), "manavivaha.in — FREE గా register చెయ్యండి", MAROON, 22, bold=True)
    _brand_bar(d, W, H, img=img)
    if not out_path:
        ensure_preview_dir()
    out_path = out_path or os.path.join(PREVIEW_DIR, "og-%s.png" % name)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path
