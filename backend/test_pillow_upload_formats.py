"""Untrusted upload bytes may only be parsed by the JPEG, PNG and WebP Pillow plugins.

Pillow ships parsers for TIFF, GIF, BMP, EPS and more; several have had memory-safety
bugs. Image.open() on member uploads must not reach them. (MPO is the exception:
Pillow produces MpoImageFile from the JPEG plugin's factory, so formats= cannot
exclude it. MPO still opens as MPO and is rejected by the format checks, unchanged
from before the restriction.)
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("pillow-upload-formats")

from PIL import Image, BmpImagePlugin, GifImagePlugin, TiffImagePlugin, JpegImagePlugin  # noqa: E402
import enterprise_sql  # noqa: E402
import photo_text  # noqa: E402
from photo_validate import validate_photo  # noqa: E402

PASS = FAIL = 0


def check(name, cond, extra=None):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} → {extra}")


def encode(fmt, size=(400, 400)):
    img = Image.effect_noise(size, 60).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


# Spy on the plugins that must never see upload bytes.
calls = {"tiff": 0, "gif": 0, "bmp": 0}


def spy(cls, key):
    orig = cls._open

    def wrapped(self):
        calls[key] += 1
        return orig(self)

    cls._open = wrapped


spy(TiffImagePlugin.TiffImageFile, "tiff")
spy(GifImagePlugin.GifImageFile, "gif")
spy(BmpImagePlugin.BmpImageFile, "bmp")

samples = {"tiff": encode("TIFF"), "gif": encode("GIF"), "bmp": encode("BMP")}
for key, raw in samples.items():
    r = validate_photo(raw, f"x.{key}")
    check(f"validate_photo rejects {key} as BAD_FORMAT", r["ok"] is False and r["reason"] == "BAD_FORMAT", r["reason"])
    check(f"validate_photo never runs the {key} parser", calls[key] == 0, calls)

    row = enterprise_sql.inspect_and_quarantine_image("TSAP-FMT-" + key.upper(), f"x.{key}", raw)
    check(f"quarantine flags {key} upload", row.get("scan_status") == "flagged", row)
    check(f"quarantine never runs the {key} parser", calls[key] == 0, calls)
    check(f"quarantine labels valid {key} as unsupported_format (not corrupt)",
          row.get("scan_reason") == f"unsupported_format:{key.upper()}", row.get("scan_reason"))

    check(f"photo_text._downscale returns {key} bytes untouched", photo_text._downscale(raw) == raw)
    check(f"photo_text never runs the {key} parser", calls[key] == 0, calls)

jpeg = encode("JPEG")
png = encode("PNG")
webp = encode("WEBP")
for name, raw in (("jpeg", jpeg), ("png", png), ("webp", webp)):
    r = validate_photo(raw, f"x.{name}")
    check(f"validate_photo still accepts {name} format (not BAD_FORMAT)", r["reason"] != "BAD_FORMAT", r["reason"])
    row = enterprise_sql.inspect_and_quarantine_image("TSAP-FMT-OK-" + name.upper(), f"x.{name}", raw)
    check(f"quarantine still recognises {name}", row.get("scan_status") in ("clean", "quarantined")
          and "unsupported" not in str(row.get("scan_reason", "")) and "corrupt" not in str(row.get("scan_reason", "")), row)

junk = b"not an image at all " + b"1" * 200
row = enterprise_sql.inspect_and_quarantine_image("TSAP-FMT-JUNK", "x.bin", junk)
check("junk bytes stay corrupt_or_non_image_payload",
      row.get("scan_status") == "flagged" and row.get("scan_reason") == "corrupt_or_non_image_payload", row)
pdf = b"%PDF-1.4 fake pdf bytes " + b"0" * 200
row = enterprise_sql.inspect_and_quarantine_image("TSAP-FMT-PDF", "x.pdf", pdf)
check("PDF stays corrupt_or_non_image_payload (stock Pillow never opened it)",
      row.get("scan_status") == "flagged" and row.get("scan_reason") == "corrupt_or_non_image_payload", row)

print(f"\n  RESULT: {PASS} pass / {FAIL} fail")
sys.exit(1 if FAIL else 0)
