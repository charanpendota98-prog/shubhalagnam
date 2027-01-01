"""Isolated real production-entry regression. All state is disposable; external sockets blocked."""
import os,sys,shutil,tempfile,subprocess,json,time,urllib.request,signal,socket
from pathlib import Path
if not os.environ.get('MANA_ENTRY_TEST_MODE'):
 for mode in ['pm2','direct-root','direct-backend']:
  env=dict(os.environ,MANA_ENTRY_TEST_MODE=mode)
  subprocess.run([sys.executable,str(Path(__file__).resolve())],env=env,check=True)
 sys.exit(0)
source=Path(__file__).resolve().parent.parent
root=Path(tempfile.mkdtemp(prefix='mv-serving-check-',dir='/var/tmp'))
try:
 release=root/'release'; shutil.copytree(source/'backend',release/'backend',ignore=shutil.ignore_patterns('__pycache__','vendor','*.log'))
 state=root/'durable'; state.mkdir()
 sys.path.insert(0,str(release/'backend'));import production_gates as G
 env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LD_LIBRARY_PATH')}
 # A production process must declare its live origins: main.py's default list
 # contains localhost:3000 and localhost:8000, and the production surface gate refuses
 # a credentialed app whose effective origins include a local one - correctly, since a
 # box that never set this is the dangerous case. The test states it rather than
 # inheriting the default.
 env.update(CORS_ORIGINS='https://manavivaha.in,https://www.manavivaha.in',APP_ENV='production',TSAP_AUTH_SECRET='isolated-test-only-'+'a'*40,ADMIN_KEY='isolated-test-only-'+'b'*40,
 EMAIL_MODE='resend',RESEND_API_KEY='isolated-test-only',MANA_VIVAHA_EMAIL_FROM='noreply@mail.manavivaha.in',
 CONTROL_ACCOUNTS_JSON=json.dumps({'owner':{'username':'isolated-test-only','password_hash':'not-a-real-password'}}),
 MANA_VIVAHA_PERSISTENT_ROOT=str(state),MANA_VIVAHA_STATE_DIR=str(state/'custom-state'),
 MANA_VIVAHA_APP_STATE_DIR=str(state/'custom-app'),MANA_VIVAHA_MEDIA_DIR=str(state/'custom-media'),
 TSAP_DB_FILE=str(state/'custom-db.json'),TSAP_TOKEN_VERSIONS_FILE=str(state/'custom-state/custom-token.json'),
 CONTROL_AUDIT_FILE=str(state/'custom-audit.jsonl'),VENDOR_POSTER_DIR=str(state/'custom-vendor'),REFERRAL_POSTER_DIR=str(state/'custom-referral'),
 MANA_VIVAHA_TEST_DATA_DIR=str(state))
 for index,(_,key,default,_) in enumerate(G.PATH_SPECS):env[key]=str(state/('custom-'+str(index)+'-'+default))
 db={k:([] if k!='otps' else {}) for k in ('users','interests','payments','otps','verified_phones','views','saves','digest')};db['storage_format']=G.STORAGE_FORMAT
 Path(env['TSAP_DB_FILE']).write_text(json.dumps(db))
 # Testing network guard: any accidental provider connect is blocked, loopback probes allowed.
 hook=root/'hook';hook.mkdir();(hook/'sitecustomize.py').write_text('''import socket
_connect=socket.socket.connect
def guarded(self,address):
    if isinstance(address,tuple) and address[0] not in ('127.0.0.1','::1','localhost'): raise RuntimeError('External network forbidden in isolated serving test')
    return _connect(self,address)
socket.socket.connect=guarded
''')
 env['PYTHONPATH']=str(hook)
 # The parity check is a==b: the list main.py serves and the list production_gates enumerates
 # must name the same paths. The count is not a third declaration of the manifest - it is a
 # floor derived from the manifest itself, so a change that drops a store from BOTH sides in
 # one edit cannot pass by agreeing with itself. It used to be `len(a)==42`, a third copy of a
 # fact the manifest already held, and it went red when the manifest legitimately grew by the
 # erasure escalations path: a guard that fails on a correct change teaches the next person to
 # edit the number instead of reading the assertion. Nothing here goes back to a literal.
 parity="import backend.main as M,production_gates as G,os; a={x:(os.path.realpath(y),z) for x,y,z in M._production_storage_paths()}; b={x:(os.path.realpath(y),z) for x,y,z in G.configured_paths(os.environ)}; assert a==b,(a,b); core={s[0] for s in G.PATH_SPECS}; assert core<=set(a),sorted(core-set(a)); print('PASS nondefault manifest parity: the served list and the enumerated list agree on every declared path, including derived creator campaign storage, the erasure ledger and the erasure audit log')"
 q=subprocess.run([sys.executable,'-c',parity],cwd=release,env=env,capture_output=True,text=True);print(q.stdout,q.stderr);assert q.returncode==0
 # Prove preflight failure blocks exec, then real allowed startup with same exact interpreter/cwd.
 bad=dict(env,EMAIL_MODE='mock');q=subprocess.run([sys.executable,'backend/serve_production.py'],cwd=release,env=bad,capture_output=True,text=True);assert q.returncode!=0 and 'Uvicorn running' not in q.stderr;print('PASS entry rejected mock config before uvicorn')
 with socket.socket() as probe:
  probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);probe.bind(('127.0.0.1',8000))
 log=open(root/'entry-process.log','w+')
 mode=os.environ['MANA_ENTRY_TEST_MODE']
 command=[sys.executable,'backend/serve_production.py'] if mode=='pm2' else [sys.executable,'-m','uvicorn','backend.main:app' if mode=='direct-root' else 'main:app','--host','127.0.0.1','--port','8000']
 p=subprocess.Popen(command,cwd=release/'backend' if mode=='direct-backend' else release,env=env,stdout=log,stderr=log,start_new_session=True)
 try:
  for _ in range(80):
   if p.poll() is not None:
    log.flush();log.seek(0)
    raise RuntimeError('serve entry exited '+str(p.returncode)+'; entry-process.log:\n'+log.read())
   log.flush();log.seek(0)
   if 'Uvicorn running on http://127.0.0.1:8000' not in log.read():time.sleep(.2);continue
   try:
    with urllib.request.urlopen('http://127.0.0.1:8000/api/auth/capabilities',timeout=1) as r:data=json.load(r)
    assert data=={'password_login':True,'login_identifier':'phone','phone_otp':False,'email_recovery_configured':True,'passkeys_configured':False,'email_optional_at_registration':True,'erasure_self_service':True},data
    try:
     urllib.request.urlopen('http://127.0.0.1:8000/api/review-links/rv_IsolatedAccessLogToken',timeout=2)
    except urllib.error.HTTPError as e:assert e.code==404
    print('PASS actual serve_production preflight -> exec uvicorn backend.main:app -> HTTP200 capabilities; isolated fixture, exact cwd/interpreter; no external network');break
   except (OSError,urllib.error.URLError):time.sleep(.2)
  else:raise RuntimeError('startup deadline')
 finally:
  os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=8)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
  log.flush();log.seek(0);rendered=log.read();assert 'rv_IsolatedAccessLogToken' not in rendered and '/api/review-links/{token:' in rendered;print(rendered);log.close()
finally:shutil.rmtree(root)
