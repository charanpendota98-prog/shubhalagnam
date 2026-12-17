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

# ---- Capacity, stated as numbers ------------------------------------------------
# How many face-check children this box runs at once. One, because each child peaks
# around 170 MiB and the box is 1 GiB: two at once risks OOM, which is worse than a
# short wait. Changing this number without measuring free memory turns a queueing
# problem into an outage.
FACE_CHECK_CONCURRENCY = 1
# How long a member's request waits for the slot before being told the site is busy.
# Under one child cycle, so a waiter has a real chance of getting in, and short enough
# that waiters cannot tie up the server's worker threads.
FACE_CHECK_WAIT_SECONDS = float(os.environ.get("MANA_VIVAHA_FACE_CHECK_WAIT_SECONDS", "3") or 3)
# The child's own wall limit. A slow box makes contention worse, because the winner
# holds the slot for longer.
FACE_CHECK_CHILD_TIMEOUT_SECONDS = float(os.environ.get("MANA_VIVAHA_FACE_CHECK_TIMEOUT_SECONDS", "5") or 5)
_MESSAGES = {
 'NO_FACE': ('No clear face was detected. Choose a recent, front-facing portrait with your face unobstructed. This automatic check can miss a valid photo; try another clear portrait.', 'స్పష్టమైన ముఖం కనిపించలేదు. ముఖం పూర్తిగా కనిపించేలా, ముందు నుంచి ఇటీవల తీసిన ఫోటోను ఎంచుకోండి. ఈ స్వయంచాలక తనిఖీ సరైన ఫోటోను కూడా గుర్తించకపోవచ్చు; మరో స్పష్టమైన ఫోటోతో ప్రయత్నించండి.'),
 'MULTIPLE_FACES': ('More than one face was detected. Choose a portrait showing only the person represented by this profile. Detection can be wrong; try another clear portrait.', 'ఒకటి కంటే ఎక్కువ ముఖాలు కనిపించాయి. ఈ ప్రొఫైల్‌లోని వ్యక్తి మాత్రమే ఉన్న ఫోటోను ఎంచుకోండి. తనిఖీలో పొరపాటు ఉండవచ్చు; మరో స్పష్టమైన ఫోటోతో ప్రయత్నించండి.'),
 'FACE_CHECK_UNAVAILABLE': ('The photo face check could not finish. Your form is still here. Try a smaller clear JPEG portrait or retry shortly. Your photo has not been approved.', 'ఫోటోలో ముఖాన్ని తనిఖీ చేయలేకపోయాం. మీ వివరాలు ఇక్కడే ఉన్నాయి. తక్కువ పరిమాణంలో ఉన్న స్పష్టమైన JPEG ఫోటోతో లేదా కొద్దిసేపటి తర్వాత ప్రయత్నించండి. మీ ఫోటో ఆమోదించబడలేదు.'),
 # Busy is not the same truth as failed, and one string covering both made members
 # decide wrongly about whether to retry. Busy means the site is working on other
 # photos; the photo itself was never judged.
 'FACE_CHECK_BUSY': ('The site is checking other photos right now. Your form is still here and your photo has not been judged yet. Try again in a moment.', 'ఈ క్షణంలో సైట్ మరో ఫోటోలను తనిఖీ చేస్తోంది. మీ వివరాలు ఇక్కడే ఉన్నాయి, మీ ఫోటో ఇంకా తనిఖీ చేయబడలేదు. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి.'),
}

def _failure(reason):
 en,te = _MESSAGES[reason]
 # FACE_CHECK_BUSY is the same 503 to the client as FACE_CHECK_UNAVAILABLE (both mean
 # "not now"), but it is a different truth and it says so in the message. The umbrella
 # reason keeps the API's status mapping unchanged; the code carries the distinction
 # for logs and for the member's own reading of the message.
 api_reason = 'FACE_CHECK_UNAVAILABLE' if reason == 'FACE_CHECK_BUSY' else reason
 out = {'ok':False,'reason':api_reason,'en':en,'te':te,
        'checks':{'face_eligibility':'unconfirmed' if api_reason=='FACE_CHECK_UNAVAILABLE' else 'not_eligible'}}
 if reason == 'FACE_CHECK_BUSY':
  out['code'] = 'FACE_CHECK_BUSY'
  out['retry_after_seconds'] = int(FACE_CHECK_WAIT_SECONDS) or 1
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
 if not data or len(data)>5*1024*1024:
  return _failure('FACE_CHECK_UNAVAILABLE')
 _deadline=time.monotonic()+FACE_CHECK_WAIT_SECONDS
 if not _GATE.acquire(timeout=max(0.0,_deadline-time.monotonic())):
  # The slot did not free inside the member's wait: the site is busy, not broken.
  return _failure('FACE_CHECK_BUSY')
 _fd=photo_gate.acquire_photo_gate(wait_seconds=max(0.0,_deadline-time.monotonic()))
 if _fd is None:
  _GATE.release()
  return _failure('FACE_CHECK_BUSY')
 try:
  if not _MODEL.is_file() or hashlib.sha256(_MODEL.read_bytes()).hexdigest()!=_MODEL_SHA:
   return _failure('FACE_CHECK_UNAVAILABLE')
  env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'PYTHONPATH':os.environ.get('PYTHONPATH',''),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OPENCV_LOG_LEVEL':'SILENT'}
  p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=FACE_CHECK_CHILD_TIMEOUT_SECONDS,check=False)
  if p.returncode or len(p.stdout)>512:return _failure('FACE_CHECK_UNAVAILABLE')
  count=json.loads(p.stdout).get('faces')
  if type(count) is not int or count<0 or count>5000:return _failure('FACE_CHECK_UNAVAILABLE')
  if count!=1:return _failure('NO_FACE' if count==0 else 'MULTIPLE_FACES')
  checks={'face_eligibility':'one_face_detected','face_count':1,'face_model':'yunet-2023mar'}
  box=_clean_box(json.loads(p.stdout).get('box'))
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
 if not data or len(data)>5*1024*1024:raise ValueError('input bounds')
 image=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR)
 if image is None:raise ValueError('decode')
 h,w=image.shape[:2]
 if min(h,w)<350 or max(h,w)>12000 or h*w>50000000:raise ValueError('dimensions')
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
