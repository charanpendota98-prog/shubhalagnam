#!/usr/bin/env bash
# mv-plaintext-sweep.sh - find plaintext copies of member data outside the encrypted archives.
#
# Read-only. Deletes nothing. Exits 1 when it finds member records in the clear, 0 when clean
# or when every hit is a synthetic fixture (sequential dummy phone numbers).
#
# Never prints phone numbers, emails or names: counts, field names and masked samples only.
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

def check_json(path):
    try:
        with open(path, 'rb') as fh:
            if fh.read(1) not in (b'{', b'['):
                return None
        d = json.load(open(path))
    except Exception:
        return None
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
    return dict(kind='json-store', records=len(recs), fields=fields[:8],
                masked=masked([p for p in phones if p]), synthetic=looks_synthetic(phones))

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
                elif name.endswith(('.sqlite3', '.sqlite', '.db')):
                    r = check_sqlite(path)
                elif name.endswith(('.tar.gz', '.tgz', '.tar', '.zip')):
                    r = check_archive(path)
                elif name.endswith(('.html', '.csv', '.tsv')):
                    r = check_export(path)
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
