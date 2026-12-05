"""Threshold calibration with synthetic variants of one disposable fixture (no real people).
Run: python tests/calibrate_photo_quality.py   Prints metrics; good variants must pass, bad must fail."""
import io, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageEnhance, ImageFilter
import photo_quality as Q

base = Image.open(Path(__file__).parent / "fixtures/nasa-astronaut.jpg").convert("RGB")

def jpg(im, q=92):
    b = io.BytesIO(); im.save(b, "JPEG", quality=q); return b.getvalue()

def canvas(face_frac_scale, size):
    cv = Image.new("RGB", (size, size), (90, 120, 150))
    s = base.resize((int(512 * face_frac_scale), int(512 * face_frac_scale)))
    cv.paste(s, ((size - s.width) // 2, (size - s.height) // 2)); return cv

good = {f"jpeg_q{q}": jpg(base, q) for q in (95, 85, 75, 60)}
good.update({"up_1024": jpg(base.resize((1024, 1024), Image.LANCZOS)),
             "down_600": jpg(base.resize((600, 600), Image.LANCZOS)),
             "bright+15%": jpg(ImageEnhance.Brightness(base).enhance(1.15)),
             "dark-15%": jpg(ImageEnhance.Brightness(base).enhance(.85)),
             "rot3": jpg(base.rotate(3, resample=Image.BICUBIC)),
             "close_crop": jpg(base.crop((100, 20, 400, 340)).resize((600, 640)))})
bad = {}
for s in (1.0, 1.5, 2.5):
    im = base.copy(); box = (148, 40, 302, 205); im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(s)), box)
    bad[f"face_blur_{s}"] = jpg(im)
bad["tiny_face_5%"] = jpg(canvas(.5, 1000))
bad["tiny_face_8%"] = jpg(canvas(.8, 900))

fails = 0
for group, items, want in (("GOOD", good, True), ("BAD", bad, False)):
    for n, d in items.items():
        a = Q._analyze(d)
        if not a or a["faces"] != 1:
            print(group, n, "no single face (handled by photo_face)", a); continue
        s, fw = a["sharp"], a["box"][2] / a["w"]
        ok = s >= Q.FACE_SHARP_MIN and fw >= Q.FACE_MIN_FRAC
        mark = "ok " if ok == want else "WRONG"
        fails += ok != want
        print(f"{mark} {group:4} {n:16} sharp={s:7.1f} face_w={fw:.3f}")
print("mismatches:", fails)
