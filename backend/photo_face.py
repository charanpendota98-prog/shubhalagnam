"""Bounded, local photo face eligibility. No recognition, identity or liveness claim."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import photo_gate
import sandbox_gates

_MODEL = Path(__file__).parent / 'models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
_MODEL_SHA = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
_GATE = threading.Lock()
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


# WHY THE CODE EXISTS: the 503 for a face-check fault carried no reason at all, and four
# of the five refusal paths printed nothing, so on 2026-12-20 an incident could not be told
# apart from a lock collision by any log on the box. Every refusal now names the path that
# refused, in the log line and in the response body. The sentence a member reads is
# unchanged: the code is for us, the sentence is for them.
_UNAVAILABLE_CODES = (
 'LOCK_BUSY',            # another photo is being checked right now; retryable at once
 'PHOTO_GATE_BUSY',      # the cross-process photo gate is held by someone else
 'MODEL_MISSING',        # the detector file is absent or its sha256 does not match
 'WORKER_TIMEOUT',       # the child ran past the five-second wall limit
 'WORKER_EXIT',          # the child exited non-zero, usually a memory cap
 'WORKER_ERROR',         # the child reported an error that is not about the image
 'WORKER_BAD_COUNT',     # the child returned an unusable face count
 'BAD_INPUT_EMPTY',      # no bytes arrived at all
 'BAD_INPUT_SIZE',       # more than 5 MB arrived
)


def _unavailable(why: str, code: str) -> dict:
    # One line per real fault, so a broken detector never looks like a small photo
    # in the log and a small photo never looks like a broken detector. The code is a
    # fixed token, so one grep counts incidents by cause.
    assert code in _UNAVAILABLE_CODES, code
    print('[photo_face] FACE_CHECK_UNAVAILABLE code=%s %s' % (code, why), flush=True)
    return _failure('FACE_CHECK_UNAVAILABLE', code=code, detail=why)


def _failure(reason, code=None, detail=None):
 en,te = _MESSAGES[reason]
 _eligibility = ('unconfirmed' if reason == 'FACE_CHECK_UNAVAILABLE'
                 else 'image_rejected' if reason in _IMAGE_REJECTIONS
                 else 'not_eligible')
 out = {'ok':False,'reason':reason,'en':en,'te':te,'checks':{'face_eligibility':_eligibility}}
 if code is not None:
  out['code']=code
  if detail:
   out['detail']=detail
 return out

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
 if not data:
  return _unavailable('no photo bytes arrived', 'BAD_INPUT_EMPTY')
 if len(data)>5*1024*1024:
  return _unavailable('photo is %d bytes, over the 5 MB bound' % len(data), 'BAD_INPUT_SIZE')
 if not _GATE.acquire(blocking=False):
  return _unavailable('another photo check holds the single-worker gate', 'LOCK_BUSY')
 _fd=photo_gate.acquire_photo_gate()
 if _fd is None:
  _GATE.release()
  return _unavailable('the cross-process photo gate is held elsewhere', 'PHOTO_GATE_BUSY')
 try:
  if not _MODEL.is_file() or hashlib.sha256(_MODEL.read_bytes()).hexdigest()!=_MODEL_SHA:
   return _unavailable('detector missing or sha256 mismatch at %s' % _MODEL, 'MODEL_MISSING')
  env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'PYTHONPATH':os.environ.get('PYTHONPATH',''),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OPENCV_LOG_LEVEL':'SILENT'}
  p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=5,check=False)
  if p.returncode or len(p.stdout)>512:
   return _unavailable('worker exited %s, stderr=%r' % (p.returncode, (p.stderr or b'')[-200:]), 'WORKER_EXIT')
  payload=json.loads(p.stdout)
  if isinstance(payload, dict) and payload.get('error'):
   code=str(payload.get('error'))
   reason=_WORKER_IMAGE_ERRORS.get(code)
   print('[photo_face] worker refused the image: %s (w=%s h=%s)' % (code, payload.get('w'), payload.get('h')), flush=True)
   return _failure(reason) if reason else _unavailable('worker error %s' % code, 'WORKER_ERROR')
  count=payload.get('faces')
  if type(count) is not int or count<0 or count>5000:return _unavailable('worker returned an unusable face count %r' % (count,), 'WORKER_BAD_COUNT')
  if count!=1:return _failure('NO_FACE' if count==0 else 'MULTIPLE_FACES')
  checks={'face_eligibility':'one_face_detected','face_count':1,'face_model':'yunet-2023mar'}
  box=_clean_box(payload.get('box'))
  if box:checks['face_box']=box
  return {'ok':True,'reason':'FACE_ELIGIBLE','en':'One face detected; staff review is still required.','te':'ఒక ముఖం గుర్తించబడింది; సిబ్బంది రివ్యూ ఇంకా అవసరం.','checks':checks}
 except subprocess.TimeoutExpired:
  return _unavailable('the worker passed the five-second wall limit', 'WORKER_TIMEOUT')
 except (OSError,ValueError,TypeError) as exc:
  return _unavailable('the worker could not be run or its answer read: %r' % (exc,), 'WORKER_ERROR')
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
