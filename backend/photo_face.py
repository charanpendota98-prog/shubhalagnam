"""Bounded, local photo face eligibility. No recognition, identity or liveness claim."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import photo_gate
import sandbox_gates

_MODEL = Path(__file__).parent / 'models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
_MODEL_SHA = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
_GATE = threading.Lock()
# A second caller used to fail the moment the lock was held: acquire(blocking=False) returned
# False and the member was told our photo check had failed, which was true and useless - the
# upload was refused for a lock, not for a photo. Two members uploading in the same second meant
# the second one lost, every time (measured: two processes, 15 calls each, one 15/15 eligible,
# the other 15/15 FACE_CHECK_UNAVAILABLE).
#
# The wait is bounded by what the critical section can actually take, not picked for feel:
#   * the child has a hard 5.0 s timeout (subprocess.run below), so a holder cannot exceed it;
#   * the rest of the section is a 232 KB model hash, the fd gate and the release - measured
#     well under 0.1 s, and the whole check on a normal photo is ~0.25 s (12 corpus images:
#     median 0.26 s, and the slow ones are the 5.0 s timeouts themselves).
# So 5.5 s covers every holder including one that times out, and the worst case a waiter adds to
# its own request is 5.5 s before its own child runs - against nginx's proxy_read_timeout of 120 s
# and a client fetch with no timeout of its own. A wait longer than that would only be waiting for
# a lock that cannot be released in time; a much shorter one leaves the 5.0 s holders losing.
_GATE_WAIT_S = 5.5
_MESSAGES = {
 'NO_FACE': ('No clear face was detected. Choose a recent, front-facing portrait with your face unobstructed. This automatic check can miss a valid photo; try another clear portrait.', 'స్పష్టమైన ముఖం కనిపించలేదు. ముఖం పూర్తిగా కనిపించేలా, ముందు నుంచి ఇటీవల తీసిన ఫోటోను ఎంచుకోండి. ఈ స్వయంచాలక తనిఖీ సరైన ఫోటోను కూడా గుర్తించకపోవచ్చు; మరో స్పష్టమైన ఫోటోతో ప్రయత్నించండి.'),
 'MULTIPLE_FACES': ('More than one face was detected. Choose a portrait showing only the person represented by this profile. Detection can be wrong; try another clear portrait.', 'ఒకటి కంటే ఎక్కువ ముఖాలు కనిపించాయి. ఈ ప్రొఫైల్‌లోని వ్యక్తి మాత్రమే ఉన్న ఫోటోను ఎంచుకోండి. తనిఖీలో పొరపాటు ఉండవచ్చు; మరో స్పష్టమైన ఫోటోతో ప్రయత్నించండి.'),
 'FACE_CHECK_IMAGE_TOO_SMALL': ('This photo is too small for the face check. Choose a larger original photo, at least 350 pixels on the shorter side.', 'ఈ ఫోటో ముఖ తనిఖీకి చాలా చిన్నది. చిన్న వైపు కనీసం 350 పిక్సెల్‌లు ఉన్న పెద్ద ఒరిజినల్ ఫోటోను ఎంచుకోండి.'),
 'FACE_CHECK_IMAGE_TOO_LARGE': ('This photo is too large for the face check. Choose a smaller copy of the same photo.', 'ఈ ఫోటో ముఖ తనిఖీకి చాలా పెద్దది. అదే ఫోటో యొక్క చిన్న కాపీని ఎంచుకోండి.'),
 'FACE_CHECK_IMAGE_INVALID': ('This file could not be read as a photo. Choose a JPEG or PNG photo and try again.', 'ఈ ఫైల్‌ను ఫోటోగా చదవలేకపోయాం. JPEG లేదా PNG ఫోటోను ఎంచుకుని మళ్లీ ప్రయత్నించండి.'),
 'FACE_CHECK_UNAVAILABLE': ('Our photo check could not run just now - that is a fault on our side, not a problem with your photo. Your form is still here. Please try again in a few minutes. Your photo has not been approved.', 'మా ఫోటో తనిఖీ ఇప్పుడు పూర్తి కాలేదు - ఇది మా వైపు సమస్య, మీ ఫోటోలో తప్పు లేదు. మీ వివరాలు ఇక్కడే ఉన్నాయి. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. మీ ఫోటో ఇంకా ఆమోదించబడలేదు.'),
}

# Reasons that describe the member's own image: something they can act on.
_IMAGE_REJECTIONS = {'FACE_CHECK_IMAGE_TOO_SMALL', 'FACE_CHECK_IMAGE_TOO_LARGE', 'FACE_CHECK_IMAGE_INVALID'}
# Worker error codes mapped to those reasons. Anything else is our failure, not theirs.
_WORKER_IMAGE_ERRORS = {'dimensions_small': 'FACE_CHECK_IMAGE_TOO_SMALL',
                        'dimensions_large': 'FACE_CHECK_IMAGE_TOO_LARGE',
                        'decode': 'FACE_CHECK_IMAGE_INVALID'}


def _unavailable(why: str) -> dict:
    # One line per real fault, so a broken detector never looks like a small photo
    # in the log and a small photo never looks like a broken detector.
    print('[photo_face] FACE CHECK UNAVAILABLE: %s' % why, flush=True)
    return _failure('FACE_CHECK_UNAVAILABLE')


def _failure(reason):
 en,te = _MESSAGES[reason]
 _eligibility = ('unconfirmed' if reason == 'FACE_CHECK_UNAVAILABLE'
                 else 'image_rejected' if reason in _IMAGE_REJECTIONS
                 else 'not_eligible')
 return {'ok':False,'reason':reason,'en':en,'te':te,'checks':{'face_eligibility':_eligibility}}

def _clean_box(raw):
 """Detector box in original-frame pixels: four non-negative ints with a real size.
 A malformed box is dropped and the photo check still passes; the duplicate
 fingerprint then falls back to a centre crop instead of failing the upload."""
 if not isinstance(raw,list) or len(raw)!=4:return None
 if any(type(v) is not int for v in raw):return None
 x,y,w,h=raw
 if w<=0 or h<=0 or x<0 or y<0:return None
 if x+w>20000 or y+h>20000:return None
 return [x,y,w,h]


def check_photo_face(data: bytes) -> dict:
 """One child at a time, no queue, five-second wall limit, no silent bypass."""
 _bypass, _why = sandbox_gates.face_bypass_allowed()
 if _bypass:
  print("[photo_face] SANDBOX FACE BYPASS ACTIVE (%s): face check skipped, not a production path" % _why, flush=True)
  return {'ok':True,'reason':'FACE_ELIGIBLE','en':'Sandbox bypass: the face check was skipped in a non-production environment.','te':'సాండ్‌బాక్స్ బైపాస్: ప్రొడక్షన్ కాని వాతావరణంలో ముఖ తనిఖీ దాటవేయబడింది.','checks':{'face_eligibility':'sandbox_bypass','sandbox_bypass':_why}}
 if not data or len(data)>5*1024*1024:
  return _failure('FACE_CHECK_UNAVAILABLE')
 # One budget for both gates, so a caller cannot wait 5.5 s twice.
 _deadline=time.monotonic()+_GATE_WAIT_S
 if not _GATE.acquire(timeout=_GATE_WAIT_S):
  return _failure('FACE_CHECK_UNAVAILABLE')
 _fd=photo_gate.acquire_photo_gate(wait_s=max(0.0,_deadline-time.monotonic()))
 if _fd is None:
  _GATE.release()
  return _failure('FACE_CHECK_UNAVAILABLE')
 try:
  if not _MODEL.is_file() or hashlib.sha256(_MODEL.read_bytes()).hexdigest()!=_MODEL_SHA:
   return _failure('FACE_CHECK_UNAVAILABLE')
  env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'PYTHONPATH':os.environ.get('PYTHONPATH',''),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OPENCV_LOG_LEVEL':'SILENT'}
  p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=5,check=False)
  if p.returncode or len(p.stdout)>512:
   return _unavailable('worker exited %s, stderr=%r' % (p.returncode, (p.stderr or b'')[-200:]))
  payload=json.loads(p.stdout)
  if isinstance(payload, dict) and payload.get('error'):
   code=str(payload.get('error'))
   reason=_WORKER_IMAGE_ERRORS.get(code)
   print('[photo_face] worker refused the image: %s (w=%s h=%s)' % (code, payload.get('w'), payload.get('h')), flush=True)
   return _failure(reason) if reason else _unavailable('worker error %s' % code)
  count=payload.get('faces')
  if type(count) is not int or count<0 or count>5000:return _unavailable('worker returned an unusable face count %r' % (count,))
  if count!=1:return _failure('NO_FACE' if count==0 else 'MULTIPLE_FACES')
  checks={'face_eligibility':'one_face_detected','face_count':1,'face_model':'yunet-2023mar'}
  box=_clean_box(payload.get('box'))
  if box:checks['face_box']=box
  return {'ok':True,'reason':'FACE_ELIGIBLE','en':'One face detected; staff review is still required.','te':'ఒక ముఖం గుర్తించబడింది; సిబ్బంది రివ్యూ ఇంకా అవసరం.','checks':checks}
 except (OSError,ValueError,TypeError,subprocess.TimeoutExpired):
  return _failure('FACE_CHECK_UNAVAILABLE')
 finally:
  photo_gate.release_photo_gate(_fd)
  _GATE.release()

def _worker():
 # Limits apply before loading native libraries. Never load them in the web process.
 import resource
 resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,384*1024*1024))
 resource.setrlimit(resource.RLIMIT_DATA,(96*1024*1024,96*1024*1024))
 resource.setrlimit(resource.RLIMIT_CPU,(3,3))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 vendor=Path(__file__).parent/'vendor'
 if vendor.is_dir():sys.path.insert(0,str(vendor))
 import cv2
 import numpy as np
 cv2.setNumThreads(1)
 data=sys.stdin.buffer.read(5*1024*1024+1)
 if not data or len(data)>5*1024*1024:
  print(json.dumps({'error':'input_bounds'}));return
 image=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR)
 if image is None:
  print(json.dumps({'error':'decode'}));return
 h,w=image.shape[:2]
 # A refused image is reported as data, not as a crash: the parent must be able to
 # say "this photo is too small" instead of "the face check could not finish".
 if min(h,w)<350:
  print(json.dumps({'error':'dimensions_small','w':int(w),'h':int(h)}));return
 if max(h,w)>12000 or h*w>50000000:
  print(json.dumps({'error':'dimensions_large','w':int(w),'h':int(h)}));return
 scale=min(320/w,320/h)
 resized=cv2.resize(image,(max(1,round(w*scale)),max(1,round(h*scale))))
 canvas=np.zeros((320,320,3),dtype=np.uint8)
 rh,rw=resized.shape[:2];canvas[:rh,:rw]=resized
 detector=cv2.FaceDetectorYN.create(str(_MODEL),'',(320,320),0.8,0.3,5000)
 _,faces=detector.detect(canvas)
 out={'faces':0 if faces is None else len(faces)}
 if faces is not None and len(faces)==1:
  # Face box in original-frame pixels, for the duplicate-photo fingerprint.
  x,y,fw,fh=[float(v)/scale for v in faces[0][:4]]
  out['box']=[max(0,int(x)),max(0,int(y)),max(0,int(fw)),max(0,int(fh))]
 print(json.dumps(out))

if __name__=='__main__' and sys.argv[1:]==['--worker']:_worker()

# ---- Boot probe -----------------------------------------------------------------
# Whether the face check can RUN is a different question from whether it ran. Without
# this, a missing opencv or a wrong model file is discovered per request: every
# registration returns 503 FACE_CHECK_UNAVAILABLE, the message tells the member to try
# again later, and nothing anywhere says the site cannot accept a new member at all.
# Measured 2026-12-22: with the model file moved away the app booted and /api/health
# answered "ok".
_HEALTH_CACHE = None
_HEALTH_LOCK = threading.Lock()


def face_check_health() -> dict:
    """Can the face check run? Cached, because the answer cannot change without a restart.

    Returns {"status": "ok"} or {"status": "unavailable", "reason": "..."} - a status an
    operator and a monitor can read, never a stack trace.
    """
    global _HEALTH_CACHE
    with _HEALTH_LOCK:
        if _HEALTH_CACHE is not None:
            return dict(_HEALTH_CACHE)
        reason = ""
        try:
            import cv2  # noqa: F401  the same import the worker does per check
        except Exception as exc:
            reason = "opencv could not be imported (%s)" % (exc,)
        if not reason:
            try:
                data = _MODEL.read_bytes()
            except Exception as exc:
                reason = "the face model is missing at %s (%s)" % (_MODEL, exc)
                data = b""
            if not reason:
                digest = hashlib.sha256(data).hexdigest()
                if digest != _MODEL_SHA:
                    reason = "the face model does not match its pinned sha256 (found %s)" % digest[:12]
        _HEALTH_CACHE = {"status": "unavailable", "reason": reason} if reason else {"status": "ok"}
        return dict(_HEALTH_CACHE)
