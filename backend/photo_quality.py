"""Face-region quality and duplicate detection. Local only, no recognition or identity claim.

face_sharpness / face_box_ok run the YuNet detector in a limited child process (same
rules as photo_face) and fail closed. phash/is_duplicate are pure Pillow.
"""
from __future__ import annotations
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import photo_gate
import photo_face as _pf
from photo_face import _GATE, _MODEL, _MODEL_SHA

# How long to wait for the shared check gate before giving up. A member arriving while
# another photo is being measured is our scheduling problem, so we wait; the wait only
# ends in "could not measure", which no longer refuses anyone.
_WAIT = getattr(_pf, '_GATE_WAIT_SECONDS', 6.0)

FACE_SHARP_MIN = 120.0     # Laplacian variance of the face crop, downscaled to at most 96px wide
FACE_MIN_FRAC = 0.12       # face box width / image width, and height / image height >= 0.12
DUP_MAX_DISTANCE = 6       # dHash bits (of 64). UNCALIBRATED for false positives: see main._photo_dup_check

_MSG = {
 'FACE_BLURRY': ("The face isn't clear in this photo. Take a new one in good light, hold the phone steady, and check that the face is sharp before you send it. A different photo works too.",
                 'ఈ ఫోటోలో ముఖం స్పష్టంగా లేదు. మంచి వెలుతురులో కొత్త ఫోటో తీయండి. తీసేటప్పుడు ఫోన్ కదలకుండా పట్టుకోండి. ముఖం బాగా కనిపిస్తుందా అని చూసుకుని పంపండి. వేరే ఫోటో పంపినా పర్వాలేదు.'),
 'FACE_TOO_SMALL': ('Your face is too small in this photo. Choose a closer portrait where your face fills more of the frame.',
                    'ఈ ఫోటోలో మీ ముఖం చాలా చిన్నగా ఉంది. ముఖం ఎక్కువగా కనిపించే దగ్గరి ఫోటోను ఎంచుకోండి.'),
 'FACE_CHECK_UNAVAILABLE': ('Our photo check could not run just now - that is a fault on our side, not a problem with your photo. Your form is still here. Please try again in a few minutes. Your photo has not been approved.',
                            'మా ఫోటో తనిఖీ ఇప్పుడు పూర్తి కాలేదు - ఇది మా వైపు సమస్య, మీ ఫోటోలో తప్పు లేదు. మీ వివరాలు ఇక్కడే ఉన్నాయి. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. మీ ఫోటో ఇంకా ఆమోదించబడలేదు.'),
}


def _num(v) -> bool:
    """A real, finite number. Rejects strings, bools, None, NaN, Infinity
    and ints too large to convert to float (math.isfinite raises OverflowError)."""
    try:
        return type(v) in (int, float) and math.isfinite(v)
    except OverflowError:
        return False


# Mirrors the worker's own input bounds: a payload outside them cannot be real worker output.
_FRAME_MIN = 350
_FRAME_MAX = 12000
_FRAME_MAX_PIXELS = 50_000_000
_FACES_MAX = 5000  # worker detector cap


def _valid_frame(w, h) -> bool:
    if type(w) is not int or type(h) is not int:
        return False  # frame is whole pixels
    return _FRAME_MIN <= min(w, h) and max(w, h) <= _FRAME_MAX and w * h <= _FRAME_MAX_PIXELS


def _valid_single_face(r) -> bool:
    box = r.get('box')
    if not (isinstance(box, list) and len(box) == 4):
        return False
    if not all(_num(v) for v in (*box, r.get('sharp'))):
        return False
    if not _valid_frame(r.get('w'), r.get('h')):
        return False
    if r['sharp'] < 0:  # Laplacian variance cannot be negative
        return False
    w, h = r['w'], r['h']
    x, y, bw, bh = box
    # box must sit inside the frame, allowing one pixel of rounding
    return bw > 0 and bh > 0 and -1 <= x <= w and -1 <= y <= h and x + bw <= w + 1 and y + bh <= h + 1


def _valid_payload(r) -> bool:
    """Full structural validation of worker output, for every face count.

    faces must be an int within the worker's detector cap; the frame w/h
    must always be present and inside the worker's own input bounds; a
    single-face payload must also carry a sane box and sharpness.
    """
    if not isinstance(r, dict):
        return False
    faces = r.get('faces')
    if type(faces) is not int or not (0 <= faces <= _FACES_MAX):
        return False
    if not _valid_frame(r.get('w'), r.get('h')):
        return False
    if faces == 1 and not _valid_single_face(r):
        return False
    return True


def _fail(reason, checks=None):
    en, te = _MSG[reason]
    return {'ok': False, 'reason': reason, 'en': en, 'te': te, 'checks': checks or {}}


def _unconfirmed(why: str) -> dict:
    """The quality check COULD NOT RUN. That is our failure, not the member's photo.

    Same policy as the face check: a measurement that ran and refused (FACE_BLURRY,
    FACE_TOO_SMALL) still refuses, because that is a decision about the photo. A
    measurement that could not be taken is a decision about us, so the member continues
    with the photo flagged for the staff queue. The log prefix stays greppable.
    """
    print('[photo_quality] FACE CHECK UNAVAILABLE: %s' % why, flush=True)
    en, te = _MSG['FACE_CHECK_UNAVAILABLE']
    return {'ok': True, 'reason': 'FACE_CHECK_UNCONFIRMED', 'en': en, 'te': te,
            'checks': {'face_quality_unconfirmed': why}}


def _analyze(data: bytes):
    """Return {'faces','w','h','box':[x,y,w,h],'sharp'} or None when unavailable."""
    if not data or len(data) > 5 * 1024 * 1024:
        return None
    if not _GATE.acquire(timeout=_WAIT):
        return None
    deadline = time.monotonic() + _WAIT
    fd = photo_gate.acquire_photo_gate()
    while fd is None and time.monotonic() < deadline:
        time.sleep(0.05)
        fd = photo_gate.acquire_photo_gate()
    if fd is None:
        _GATE.release()
        return None
    try:
        if not _MODEL.is_file() or hashlib.sha256(_MODEL.read_bytes()).hexdigest() != _MODEL_SHA:
            return None
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'PYTHONPATH': os.environ.get('PYTHONPATH', ''),
               'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'OPENCV_LOG_LEVEL': 'SILENT'}
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker'], input=data,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=5, check=False)
        if p.returncode or len(p.stdout) > 512:
            return None
        r = json.loads(p.stdout)
        if not _valid_payload(r):
            return None  # malformed payload: fail closed, never raise into a 500
        return r
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return None
    finally:
        photo_gate.release_photo_gate(fd)
        _GATE.release()


def face_sharpness(data: bytes) -> dict:
    r = _analyze(data)
    if r is None:
        return _unconfirmed('worker could not run (no measurement)')
    if r['faces'] != 1:   # count problems are reported by photo_face; do not double-reject here
        return {'ok': True, 'reason': 'SKIPPED', 'en': '', 'te': '', 'checks': {'face_count': r['faces']}}
    sharp = float(r.get('sharp', 0))
    checks = {'face_sharp': round(sharp, 1)}
    if sharp < FACE_SHARP_MIN:
        return _fail('FACE_BLURRY', checks)
    return {'ok': True, 'reason': 'OK', 'en': '', 'te': '', 'checks': checks}


def face_box_ok(data: bytes) -> dict:
    r = _analyze(data)
    if r is None:
        return _unconfirmed('worker could not run (no measurement)')
    if r['faces'] != 1:
        return {'ok': True, 'reason': 'SKIPPED', 'en': '', 'te': '', 'checks': {'face_count': r['faces']}}
    _, _, bw, bh = r['box']
    fw, fh = bw / r['w'], bh / r['h']
    checks = {'face_w_frac': round(fw, 3), 'face_h_frac': round(fh, 3)}
    if fw < FACE_MIN_FRAC or fh < FACE_MIN_FRAC:
        return _fail('FACE_TOO_SMALL', checks)
    return {'ok': True, 'reason': 'OK', 'en': '', 'te': '', 'checks': checks}


def face_quality(data: bytes) -> dict:
    """One worker run per request: face size and face sharpness together.

    Face count != 1 is SKIPPED (photo_face owns count rejections).
    """
    r = _analyze(data)
    if r is None:
        return _unconfirmed('worker could not run (no measurement)')
    if r['faces'] != 1:
        return {'ok': True, 'reason': 'SKIPPED', 'en': '', 'te': '', 'checks': {'face_count': r['faces']}}
    _, _, bw, bh = r['box']
    fw, fh = bw / r['w'], bh / r['h']
    checks = {'face_w_frac': round(fw, 3), 'face_h_frac': round(fh, 3),
              'face_sharp': round(float(r.get('sharp', 0)), 1)}
    if fw < FACE_MIN_FRAC or fh < FACE_MIN_FRAC:
        return _fail('FACE_TOO_SMALL', checks)
    if checks['face_sharp'] < FACE_SHARP_MIN:
        return _fail('FACE_BLURRY', checks)
    return {'ok': True, 'reason': 'OK', 'en': '', 'te': '', 'checks': checks}


SCREEN_SIZES = {(1080, 1920), (1080, 2400), (1080, 2340), (1080, 2408), (1170, 2532), (1179, 2556), (1284, 2778),
                (1290, 2796), (750, 1334), (828, 1792), (1440, 3200), (1440, 3120), (1080, 2220), (720, 1600), (720, 1520)}


def synthetic_signals(data: bytes) -> dict:
    """Weak, record-only hints that an image may be a screenshot, illustration or edited render.
    Never a reject reason: staff see these next to the photo. Pure Pillow, no recognition."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    fmt, (w, h) = im.format, im.size
    try:
        exif = bool(im.getexif().get(271))   # camera Make tag
    except Exception:
        exif = False
    small = im.convert('RGB').resize((96, 96))
    raw = small.tobytes()
    colors = len({raw[i:i + 3] for i in range(0, len(raw), 3)})
    sig = {
        'screen_size': (min(w, h), max(w, h)) in SCREEN_SIZES,
        'no_camera_exif': not exif,
        'png_format': fmt == 'PNG',
        'distinct_colors_96px': colors,
        'few_colors': colors < 400,
    }
    sig['maybe_screenshot'] = bool(sig['screen_size'] and sig['no_camera_exif'] and sig['png_format'])
    sig['maybe_illustration'] = bool(sig['few_colors'])
    return sig


def phash(data: bytes) -> int:
    """64-bit dHash. Survives re-encoding and resizing; not a recognition feature."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert('L').resize((9, 8), Image.LANCZOS)
    px = list(im.tobytes())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (1 if px[row * 9 + col] > px[row * 9 + col + 1] else 0)
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count('1')


def is_duplicate(h: int, known: dict, exclude: str | None = None):
    """Return the owner id of a near-identical stored photo, else None."""
    for owner, other in known.items():
        if owner != exclude and hamming(h, other) <= DUP_MAX_DISTANCE:
            return owner
    return None


def _worker():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_DATA, (96 * 1024 * 1024, 96 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    vendor = Path(__file__).parent / 'vendor'
    if vendor.is_dir():
        sys.path.insert(0, str(vendor))
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    data = sys.stdin.buffer.read(5 * 1024 * 1024 + 1)
    if not data or len(data) > 5 * 1024 * 1024:
        raise ValueError('input bounds')
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('decode')
    h, w = image.shape[:2]
    if min(h, w) < 350 or max(h, w) > 12000 or h * w > 50000000:
        raise ValueError('dimensions')
    scale = min(320 / w, 320 / h)
    resized = cv2.resize(image, (max(1, round(w * scale)), max(1, round(h * scale))))
    canvas = np.zeros((320, 320, 3), dtype=np.uint8)
    rh, rw = resized.shape[:2]
    canvas[:rh, :rw] = resized
    detector = cv2.FaceDetectorYN.create(str(_MODEL), '', (320, 320), 0.8, 0.3, 5000)
    _, faces = detector.detect(canvas)
    n = 0 if faces is None else len(faces)
    out = {'faces': n, 'w': w, 'h': h}
    if n == 1:
        x, y, fw, fh = [float(v) / scale for v in faces[0][:4]]
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(w, int(x + fw)), min(h, int(y + fh))
        out['box'] = [x0, y0, x1 - x0, y1 - y0]
        crop = image[y0:y1, x0:x1]
        if crop.size:
            cw = min(crop.shape[1], 96)  # downscale only, never invent detail
            g = cv2.cvtColor(cv2.resize(crop, (cw, max(1, int(cw * crop.shape[0] / crop.shape[1])))), cv2.COLOR_BGR2GRAY)
            out['sharp'] = float(cv2.Laplacian(g, cv2.CV_64F).var())
        else:
            out['sharp'] = 0.0
    print(json.dumps(out))


if __name__ == '__main__' and sys.argv[1:] == ['--worker']:
    _worker()
