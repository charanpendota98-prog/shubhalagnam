#!/usr/bin/env bash
# mv-plaintext-sweep.sh - find plaintext copies of member data outside the encrypted archives.
#
# Read-only. Deletes nothing. Exits 1 when it finds member records in the clear, 0 when clean
# or when every hit is a synthetic fixture (sequential dummy phone numbers).
#
# Never prints phone numbers, emails or names: counts, field names and masked samples only.
#
# What counts as a hit: a member store (.json, .jsonl/.ndjson, sqlite, an archive wrapping one),
# a rendered export carrying several distinct numbers, a CREDENTIAL artefact (a captured process
# environment: key names are reported, values never are), and a truncated or renamed copy of any
# of those, caught by content rather than by suffix. 2026-12-27: the filter used to be four
# exact-suffix branches, so data_db.json.tmp and every .jsonl were opened by nobody, and a
# credential file was invisible because it is not member-shaped. Both were proved with fixtures
# of identical content under three names - see the selftest cases AA-AD.
#
#   ./mv-plaintext-sweep.sh                 # scan the default roots on this machine
#   ./mv-plaintext-sweep.sh --json          # same, machine-readable
#   ./mv-plaintext-sweep.sh --roots /tmp /srv
#   ./mv-plaintext-sweep.sh --selftest      # prove the detector still fires
#
# Default roots on the production box deliberately skip the live data root and the encrypted
# backup directory: those are supposed to hold member records.
set -u
exec python3 - "$@" <<'PY'
import json, os, re, sqlite3, sys, tarfile, tempfile, time, zipfile, shutil

DEFAULT_ROOTS = ['/home/ubuntu', '/tmp', '/var/tmp', '/opt', '/srv', '/root', '/mnt', '/media']
SKIP_DIR = ('node_modules', 'site-packages', 'dist-packages', '__pycache__', '/.git', '/.next',
            '/.cache', '/venv', '/proc', '/sys', '/dev', '/run')
# Never report the places that are meant to hold member data, or the ciphertext.
DEFAULT_EXCLUDE = ['/home/ubuntu/manavivaha-data', '/home/ubuntu/releases',
                   # Referral partner sheet: business contacts, not members. Runtime data the
                   # backend serves to the admin partners download, correctly gitignored, and
                   # it must stay on the box, so it is legitimate and not a hit.
                   '/home/ubuntu/shubhalagnam/backend/referral_partners.csv']
MEMBER_TABLES = ('identity_members', 'members', 'users')
PHONE_KEYS = ('phone', 'mobile', 'whatsapp', 'email')

def masked(values):
    out = []
    for v in values[:3]:
        v = str(v)
        out.append(v[:2] + '*' * max(len(v) - 6, 0) + v[-4:] if len(v) > 6 else '*' * len(v))
    return out

def looks_synthetic(phones):
    """Sequential dummy numbers (98xxxx0000, 0001, ...) or a single repeated value."""
    phones = [p for p in phones if p]
    if len(set(phones)) <= 2:
        return True
    tails = []
    for p in phones[:40]:
        m = re.search(r'(\d{4})$', str(p))
        if not m:
            return False
        tails.append(int(m.group(1)))
    return tails == list(range(tails[0], tails[0] + len(tails)))

# A captured process environment is a credential artefact: it holds ADMIN_KEY, RESEND_API_KEY,
# TSAP_AUTH_SECRET and the referral salt WITH THEIR VALUES. It is not member-shaped, so the
# member-store detector never fired on one and it sat in plaintext in /tmp for nineteen hours on
# 2026-12-26. Report the KEY NAMES only; a value must never reach the report or the journal.
SECRET_KEY_RE = re.compile(r'KEY|TOKEN|SECRET|PASS|CRED|SALT|AUTH|PRIVATE|DSN|COOKIE', re.I)

def check_credentials(doc):
    if not isinstance(doc, dict):
        return None
    env = doc.get('env')
    if not isinstance(env, dict) or not env:
        return None
    if 'captured_at' not in doc and 'pid' not in doc:
        return None
    secret = sorted(k for k in env if isinstance(k, str) and SECRET_KEY_RE.search(k))
    if not secret:
        return None
    return dict(kind='credential-store', records=len(env), fields=secret[:8],
                masked=[], synthetic=False)

def users_hit(d, kind):
    """A member store as a whole document: {'users': {...}} or {'users': [...]}."""
    if not isinstance(d, dict):
        return None
    u = d.get('users')
    recs = list(u.values()) if isinstance(u, dict) else (u if isinstance(u, list) else None)
    if not recs or not isinstance(recs[0], dict):
        return None
    fields = sorted({k for r in recs[:50] if isinstance(r, dict) for k in r
                     if any(t in k.lower() for t in PHONE_KEYS)})
    if not fields:
        return None
    phones = [r.get('phone') or r.get('phone_number') or r.get('mobile') or ''
              for r in recs if isinstance(r, dict)]
    return dict(kind=kind, records=len(recs), fields=fields[:8],
                masked=masked([p for p in phones if p]), synthetic=looks_synthetic(phones))

def text_scan(path):
    """Last resort for a store that will not parse: a truncated write, a half-copied file.
    A store caught mid-write is still a store, and before this existed it was invisible."""
    try:
        if os.path.getsize(path) > 64 * 1024 * 1024:
            return None
        text = open(path, 'r', errors='ignore').read()
    except Exception:
        return None
    nums = set(re.findall(r'(?<!\d)(?:\+91)?([6-9]\d{9})(?!\d)', text))
    mails = set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', text))
    if len(nums) < 3 and len(mails) < 3:
        return None
    fields = (['phone'] if len(nums) >= 3 else []) + (['email'] if len(mails) >= 3 else [])
    return dict(kind='text-scan', records=max(len(nums), len(mails)), fields=fields,
                masked=masked(sorted(nums)), synthetic=False)

def check_json(path):
    try:
        with open(path, 'rb') as fh:
            if fh.read(1) not in (b'{', b'['):
                return None
        d = json.load(open(path))
    except Exception:
        return text_scan(path)
    return users_hit(d, 'json-store') or check_credentials(d)

def check_jsonl(path):
    """JSON Lines: one document per line, or one whole store on a single line. Neither was
    opened before 2026-12-27 - profile_history.jsonl and control-audit.jsonl live in the store
    and a copy of either in /tmp was invisible to every sweep."""
    try:
        if os.path.getsize(path) > 256 * 1024 * 1024:
            return None
        docs = []
        with open(path, 'r', errors='ignore') as fh:
            for i, line in enumerate(fh):
                if i >= 5000:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    docs.append(json.loads(line))
                except Exception:
                    continue
        for d in docs:
            r = users_hit(d, 'jsonl-store') or check_credentials(d)
            if r:
                return r
        flat = [d for d in docs if isinstance(d, dict)
                and any(str(k).lower() in ('phone', 'phone_number', 'mobile', 'normalized_phone',
                                           'email', 'phone_last4') for k in d)]
        if len(flat) >= 3:
            fields = sorted({k for r in flat[:50] for k in r
                             if any(t in str(k).lower() for t in PHONE_KEYS)})
            if fields:
                phones = [r.get('phone') or r.get('normalized_phone') or r.get('mobile') or ''
                          for r in flat]
                return dict(kind='jsonl-store', records=len(flat), fields=fields[:8],
                            masked=masked([p for p in phones if p]), synthetic=looks_synthetic(phones))
        return text_scan(path) if not docs else None
    except Exception:
        return None

def check_loose(path):
    """A copy under any other name - .tmp, .bak, .old, no suffix at all. Sniff the bytes: a store
    renamed is still a store, and a name is the easiest thing about a file to change."""
    try:
        with open(path, 'rb') as fh:
            head = fh.read(16)
    except Exception:
        return None
    if not head:
        return None
    if head[:1] in (b'{', b'['):
        if path.endswith(('.json', '.jsonl')):
            return None
        try:
            d = json.load(open(path))
        except Exception:
            return text_scan(path)
        return users_hit(d, 'json-store') or check_credentials(d)
    if head.startswith(b'SQLite format 3'):
        return check_sqlite(path)
    if head[:2] == b'\x1f\x8b' or head[:4] == b'PK\x03\x04' or head[257:262] == b'ustar':
        return check_archive(path)
    return None

def check_sqlite(path):
    try:
        con = sqlite3.connect('file:' + path + '?mode=ro', uri=True)
        tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
    except Exception:
        return None
    for t in tabs:
        if t in MEMBER_TABLES:
            try:
                n = con.execute('select count(*) from "%s"' % t).fetchone()[0]
                cols = [c[1] for c in con.execute('PRAGMA table_info("%s")' % t)]
            except Exception:
                return None
            return dict(kind='sqlite', records=n, table=t,
                        fields=[c for c in cols if any(p in c.lower() for p in PHONE_KEYS)][:8])
    return None

def check_archive(path):
    try:
        if path.endswith(('.tar.gz', '.tgz', '.tar')):
            with tarfile.open(path) as t:
                names = t.getnames()
        elif path.endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
        else:
            return None
    except Exception:
        return None
    hits = [n for n in names if n.endswith('state/data_db.json')]
    if not hits:
        return None
    # An archive is only as safe as what is inside it: read the member store and judge it.
    inner = hits[0]
    records, synthetic = None, False
    try:
        if path.endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                d = json.loads(z.read(inner))
        else:
            with tarfile.open(path) as t:
                d = json.loads(t.extractfile(inner).read())
        u = d.get('users')
        recs = list(u.values()) if isinstance(u, dict) else (u if isinstance(u, list) else [])
        records = len(recs)
        synthetic = looks_synthetic([(r.get('phone') or r.get('phone_number') or '') for r in recs if isinstance(r, dict)])
    except Exception:
        pass
    return dict(kind='archive', records=records, fields=[], inner=inner, synthetic=synthetic)

def check_export(path):
    """Rendered exports that carry several distinct mobile numbers."""
    try:
        if os.path.getsize(path) > 20 * 1024 * 1024:
            return None
        text = open(path, 'r', errors='ignore').read()
    except Exception:
        return None
    nums = set(re.findall(r'(?<!\d)(?:\+91)?([6-9]\d{9})(?!\d)', text))
    if len(nums) < 3:
        return None
    return dict(kind='export', records=len(nums), fields=['phone'],
                masked=masked(sorted(nums)), synthetic=looks_synthetic(sorted(nums)))

def effective_exclude(argv):
    """Built-in exclusions plus any --exclude values, so a caller cannot drop the defaults."""
    out = list(DEFAULT_EXCLUDE)
    if '--exclude' in argv:
        i = argv.index('--exclude')
        for extra in argv[i + 1:]:
            if not extra.startswith('--') and extra not in out:
                out.append(extra)
    return out


def scan(roots, exclude):
    hits, scanned = [], 0
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            if any(d.endswith(('.dist-info', '.egg-info')) for d in dirnames):
                # a pip --target or virtualenv install root: packaged test data, not user data
                dirnames[:] = []
                continue
            if any(s in dirpath for s in SKIP_DIR) or any(dirpath.startswith(e) for e in exclude):
                dirnames[:] = []
                continue
            for name in filenames:
                path = os.path.join(dirpath, name)
                if path in exclude:
                    continue
                try:
                    st = os.lstat(path)
                except OSError:
                    continue
                if not os.path.isfile(path) or st.st_size == 0 or st.st_size > 300 * 1024 * 1024:
                    continue
                scanned += 1
                r = None
                if name.endswith('.json'):
                    r = check_json(path)
                elif name.endswith(('.jsonl', '.ndjson')):
                    r = check_jsonl(path)
                elif name.endswith(('.sqlite3', '.sqlite', '.db')):
                    r = check_sqlite(path)
                elif name.endswith(('.tar.gz', '.tgz', '.tar', '.zip')):
                    r = check_archive(path)
                elif name.endswith(('.html', '.csv', '.tsv')):
                    r = check_export(path)
                else:
                    # Every other name, including .tmp: decided by content, cheaply, from the
                    # first sixteen bytes. This is the branch that would have caught
                    # /tmp/bkproof/data/state/data_db.json.tmp and the two process-env dumps.
                    r = check_loose(path)
                if r:
                    r['path'] = path
                    r['bytes'] = st.st_size
                    hits.append(r)
    return hits, scanned

def selftest():
    tmp = tempfile.mkdtemp(prefix='mv-sweep-selftest-')
    ok = True
    def expect(label, cond):
        nonlocal ok
        print(('PASS ' if cond else 'FAIL ') + label)
        ok = ok and cond
    try:
        real = os.path.join(tmp, 'real', 'state')
        os.makedirs(real)
        json.dump({'users': {str(i): {'phone': '98%08d' % (i * 7919), 'email': 'a@b.c'} for i in range(5)}},
                  open(os.path.join(real, 'data_db.json'), 'w'))
        con = sqlite3.connect(os.path.join(real, 'identity_phase2.sqlite3'))
        con.execute('create table identity_members (id text, normalized_phone text, email text)')
        con.executemany('insert into identity_members values (?,?,?)',
                        [(str(i), '98%08d' % (i * 31), 'x@y.z') for i in range(3)])
        con.commit(); con.close()
        fake = os.path.join(tmp, 'fixture', 'state')
        os.makedirs(fake)
        json.dump({'users': {str(i): {'phone': '980000%04d' % i} for i in range(10)}},
                  open(os.path.join(fake, 'data_db.json'), 'w'))
        tar = os.path.join(tmp, 'plain.tar.gz')
        with tarfile.open(tar, 'w:gz') as t:
            t.add(os.path.join(real, 'data_db.json'), arcname='data/state/data_db.json')
        excl = os.path.join(tmp, 'excluded')
        os.makedirs(os.path.join(excl, 'state'))
        shutil.copy(os.path.join(real, 'data_db.json'), os.path.join(excl, 'state', 'data_db.json'))

        hits, _ = scan([tmp], [excl])
        by = {}
        for h in hits:
            by.setdefault(h['kind'], []).append(h)
        expect('finds a json member store', any(h['path'].endswith('real/state/data_db.json') for h in hits))
        expect('finds a member sqlite', any(h['kind'] == 'sqlite' and h['records'] == 3 for h in hits))
        expect('finds an unencrypted archive', any(h['kind'] == 'archive' for h in hits))
        expect('flags the real store as not synthetic',
               any(h['path'].endswith('real/state/data_db.json') and not h['synthetic'] for h in hits))
        expect('flags the sequential fixture as synthetic',
               any(h['path'].endswith('fixture/state/data_db.json') and h['synthetic'] for h in hits))
        expect('honours the exclude root', not any(h['path'].startswith(excl) for h in hits))
        expect('never prints a phone number', all('98000000' not in json.dumps(h) for h in hits))
        # --- the 27 December gaps, each one proved with content rather than reasoned about ----
        gap = os.path.join(tmp, 'gap', 'state')
        os.makedirs(gap, exist_ok=True)
        store = json.dumps({'users': {str(i): {'phone': '9%09d' % (837461029 + i * 37),
                                              'email': 'm%d@example.org' % i} for i in range(6)}})
        open(os.path.join(gap, 'data_db.json'), 'w').write(store)
        open(os.path.join(gap, 'data_db.json.tmp'), 'w').write(store)
        open(os.path.join(gap, 'data_db.jsonl'), 'w').write(store + '\n')
        open(os.path.join(gap, 'history.jsonl'), 'w').write(''.join(
            json.dumps({'phone': '9%09d' % (837461029 + i * 37), 'email': 'm%d@example.org' % i}) + '\n'
            for i in range(6)))
        open(os.path.join(gap, 'data_db.json.trunc'), 'w').write(store[:len(store) // 2])
        open(os.path.join(gap, 'process-env-20261227T000000Z.json'), 'w').write(json.dumps(
            {'captured_at': '2026-12-27T00:00:00Z', 'pid': 4242,
             'env': {'ADMIN_KEY': 'value-must-never-be-printed', 'RESEND_API_KEY': 'value-must-never-be-printed',
                     'PATH': '/usr/bin'}}))
        open(os.path.join(gap, 'config.json'), 'w').write(json.dumps(
            {'captured_at': '2026-12-27T00:00:00Z', 'env': {'PATH': '/usr/bin', 'PORT': '8080'}}))
        ghits, _ = scan([tmp], [excl])
        def gap_hit(suffix, kind=None, real=None):
            return [h for h in ghits if h['path'].endswith(suffix)
                    and (kind is None or h['kind'] == kind)
                    and (real is None or (not h['synthetic']) == real)]
        expect('a store named .json is a hit', bool(gap_hit('state/data_db.json', 'json-store')))
        expect('a store named .json.tmp is a hit, not skipped by its suffix',
               bool(gap_hit('state/data_db.json.tmp')) and bool(gap_hit('state/data_db.json.tmp', 'json-store')))
        expect('a store named .jsonl is a hit', bool(gap_hit('state/data_db.jsonl', 'jsonl-store')))
        expect('a .jsonl of member records is a hit', bool(gap_hit('state/history.jsonl', 'jsonl-store')))
        expect('a truncated store is a hit by text scan', bool(gap_hit('state/data_db.json.trunc', 'text-scan')))
        expect('a captured process environment is a REAL credential hit',
               bool(gap_hit('process-env-20261227T000000Z.json', 'credential-store', True)))
        cred = (gap_hit('process-env-20261227T000000Z.json') or [{}])[0]
        expect('and it names keys, not values',
               'ADMIN_KEY' in (cred.get('fields') or []) and 'value-must-never-be-printed' not in json.dumps(cred))
        expect('a config file with no member or secret shape is not a hit',
               not gap_hit('gap/config.json'))
        shutil.rmtree(os.path.join(tmp, 'gap'), ignore_errors=True)
        fake_tar = os.path.join(tmp, 'fixture.tar.gz')
        with tarfile.open(fake_tar, 'w:gz') as t:
            t.add(os.path.join(fake, 'data_db.json'), arcname='data/state/data_db.json')
        hits2, _ = scan([tmp], [excl])
        expect('an archive wrapping a real store is REAL',
               any(h['kind'] == 'archive' and h['path'] == tar and not h['synthetic'] for h in hits2))
        expect('an archive wrapping a fixture is SYNTHETIC',
               any(h['kind'] == 'archive' and h['path'] == fake_tar and h['synthetic'] for h in hits2))
        pkg = os.path.join(tmp, 'install')
        os.makedirs(os.path.join(pkg, 'lib', 'tests', 'data'))
        os.makedirs(os.path.join(pkg, 'lib-1.0.dist-info'))
        with open(os.path.join(pkg, 'lib', 'tests', 'data', 'numeric.csv'), 'w') as fh:
            fh.write('a,b\n' + '\n'.join('%d,%d' % (9876543210 + i, 7654321098 + i) for i in range(40)))
        bare = os.path.join(tmp, 'bare-export.csv')
        with open(bare, 'w') as fh:
            fh.write('phone\n' + '\n'.join('9%09d' % (i * 7919) for i in range(1, 6)))
        hits3, _ = scan([tmp], [excl])
        expect('ignores a pip --target install tree',
               not any(h['path'].startswith(pkg) for h in hits3))
        expect('still flags a bare phone export outside a package tree',
               any(h['path'] == bare and h['kind'] == 'export' for h in hits3))
        legit = os.path.join(tmp, 'legit-sheet.csv')
        with open(legit, 'w') as fh:
            fh.write('name,phone\n' + '\n'.join('p%d,9%09d' % (i, i * 7919) for i in range(1, 6)))
        hits4, _ = scan([tmp], [excl, legit])
        expect('honours an excluded single file', not any(h['path'] == legit for h in hits4))
        hits5, _ = scan([tmp], [excl])
        expect('that same file is a hit when it is not excluded',
               any(h['path'] == legit and h['kind'] == 'export' for h in hits5))
        got = effective_exclude(['--exclude', '/x', '--roots', '/tmp'])
        expect('--exclude adds to the built-in exclusions instead of replacing them',
               '/x' in got and DEFAULT_EXCLUDE[0] in got)
        expect('the referral partner sheet stays excluded when --exclude is passed',
               '/home/ubuntu/shubhalagnam/backend/referral_partners.csv' in got)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('SELFTEST ' + ('PASSED' if ok else 'FAILED'))
    return 0 if ok else 1

def main(argv):
    if '--selftest' in argv:
        return selftest()
    roots, exclude, as_json = DEFAULT_ROOTS, list(DEFAULT_EXCLUDE), '--json' in argv
    if '--roots' in argv:
        i = argv.index('--roots')
        roots = [a for a in argv[i + 1:] if not a.startswith('--')]
    if '--exclude' in argv:
        # --exclude adds to the built-in list, it does not replace it. Replacing was a
        # trap: the systemd unit passes --exclude for the live data root, which silently
        # dropped every other built-in exclusion, including the referral partner sheet.
        i = argv.index('--exclude')
        for extra in argv[i + 1:]:
            if not extra.startswith('--') and extra not in exclude:
                exclude.append(extra)
    started = time.time()
    hits, scanned = scan(roots, exclude)
    real = [h for h in hits if not h.get('synthetic')]
    if as_json:
        print(json.dumps(dict(roots=roots, exclude=exclude, scanned=scanned, seconds=round(time.time() - started, 2),
                              hits=hits, real_hits=len(real)), indent=1))
    else:
        print('roots: %s' % ' '.join(roots))
        print('excluded: %s' % ' '.join(exclude))
        print('scanned %d files in %.2fs' % (scanned, time.time() - started))
        for h in hits:
            print('%-9s %10d B %-58s %s' % (h['kind'], h['bytes'], h['path'],
                                            'records=%s fields=%s %s' % (h.get('records'), ','.join(h.get('fields') or [])[:60],
                                                                         'SYNTHETIC' if h.get('synthetic') else 'REAL')))
        print('hits=%d real=%d synthetic=%d' % (len(hits), len(real), len(hits) - len(real)))
    return 1 if real else 0

sys.exit(main(sys.argv[1:]))
PY
