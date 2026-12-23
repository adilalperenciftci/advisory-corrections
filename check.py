"""Does a published release contain the fix? Reads files only, never installs or runs them.
usage: python -I check.py calibrate      (needs the folders g0 and g1 and the packaging library)"""
import collections, concurrent.futures, hashlib, http.client, io, json, os, re, shutil
import subprocess, sys, tarfile, tempfile, time, urllib.error, urllib.request, zipfile
from packaging.version import InvalidVersion, Version

SRC = tuple("." + x for x in ("py pyx pxd pxi js jsx ts tsx vue c h cc cpp hpp cxx rs go java php rb sh ps1 pl scala "
    "html htm tmpl tpl mako j2 jinja jinja2 xml json yaml yml toml cfg ini conf in sql txt").split())
SKIP = re.compile(r"(^|/)(tests?|docs?|examples?|\.github)/|test_|_test\.|conftest|setup\.py|version|CHANGE")
DULL = re.compile(r"(import |from .* import|#|//|\*|/\*|\"\"\"|''')")
COMMIT = re.compile(r"(https://github\.com/[^/\s]+/[^/\s]+)/commit/([0-9a-f]{40})")

def fetch(url, limit=60_000_000):
    for wait in (0, 3, 15):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read(limit + 1)
            return data if len(data) <= limit else None
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
        except (OSError, http.client.HTTPException):
            pass
    return None

def git_diff(repo, sha):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    for wait in (0, 5):
        time.sleep(wait)
        d = tempfile.mkdtemp()
        def git(*a):
            return subprocess.run(["git", "-c", "credential.helper=", "-C", d, *a],
                                  capture_output=True, env=env, timeout=180)
        try:
            git("init", "-q"); git("remote", "add", "origin", repo)
            if git("fetch", "-q", "--depth", "2", "--filter=blob:none", "origin", sha).returncode:
                continue
            git("config", "remote.origin.promisor", "true")
            git("config", "remote.origin.partialclonefilter", "blob:none")
            r = git("diff", "--no-ext-diff", "--no-textconv", sha + "^1", sha)
            if r.returncode == 0:
                return r.stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            pass
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return None

def parse(diff):
    """{file: {"+": lines only added, "-": lines only removed, " ": unchanged lines}}, long source lines only"""
    raw, name = collections.defaultdict(lambda: {"+": [], "-": [], " ": []}), None
    for line in diff.split("\n"):
        if line.startswith("diff --git"):
            name = line.split(" b/")[-1]
        elif name and not line.startswith(("+++", "---")) and line[:1] in ("+", "-", " ") and line[1:].strip():
            raw[name][line[0]].append(line[1:].strip())
    out = {}
    for f, p in raw.items():
        if f.endswith(SRC) and not SKIP.search(f) and (p["+"] or p["-"]):
            keep = lambda lines, other: [x for x in lines if x not in other and len(x) >= 20 and not DULL.match(x)]
            out[f] = {"+": keep(p["+"], set(p["-"])), "-": keep(p["-"], set(p["+"])), " ": keep(p[" "], ())}
    return out

def release_files(entries):
    e = min(entries, key=lambda f: (f["packagetype"] != "sdist", f["size"], f["filename"]))
    data = fetch(e["url"])
    if data is None or hashlib.sha256(data).hexdigest() != e["digests"]["sha256"]:
        return None
    out = {}
    try:
        if e["filename"].endswith((".whl", ".zip", ".egg")):
            z = zipfile.ZipFile(io.BytesIO(data))
            items = ((i.filename, i.file_size, lambda i=i: z.read(i)) for i in z.infolist())
        else:
            t = tarfile.open(fileobj=io.BytesIO(data))
            items = ((m.name, m.size, lambda m=m: t.extractfile(m).read()) for m in t if m.isfile())
        for name, size, read in items:
            if name.endswith(SRC) and size < 4_000_000:
                out[name] = {x.strip() for x in read().decode("utf-8", "replace").split("\n")}
    except (tarfile.TarError, zipfile.BadZipFile, OSError, EOFError):
        return None
    return out

def find(name, files):
    """the release file matching the longest end of the path, at least folder and file name"""
    p = name.split("/")
    for k in range(max(1, len(p) - 1)):
        end = "/".join(p[k:])
        hits = [x for x in files if x == end or x.endswith("/" + end)]
        if hits:
            return files[min(hits, key=lambda x: (len(x), x))]
    return None

def state(commit, files):
    """one fix commit in one release: fixed, unfixed, absent, few or mixed, plus the counts behind it"""
    n = collections.Counter(files=len(commit))
    for name, lines in commit.items():
        have = find(name, files)
        n["missing"] += have is None
        for k in "+- ":
            n[k] += len(lines[k]); n["in" + k] += sum(x in have for x in lines[k]) if have else 0
    new, old, ctx = (n["in" + k] / n[k] if n[k] else None for k in "+- ")
    same_place = n[" "] >= 2 and ctx >= .6
    if not n["+"] + n["-"]:
        s = "few"
    elif n["missing"] == n["files"]:
        s = "absent"
    elif (n["+"] and new >= .6) or (not n["+"] and old == 0 and same_place):
        s = "fixed"
    elif (not n["+"] or new <= .2) and (old >= .6 if n["-"] else same_place):
        s = "unfixed"
    else:
        s = "mixed"
    return s, dict(n)

def pick(vs):
    """vs: sorted list of (Version, name, existed at t0, first verdict, later verdict), True means affected.
    Returns the flipped release next to a fix boundary, its control and what both verdicts say about the control."""
    for n in range(len(vs) - 1, 0, -1):
        if not (vs[n - 1][4] and not vs[n][4]):
            continue
        below = next((q for q in reversed(vs[:n]) if q[2]), None)
        above = next((q for q in vs[n:] if q[2]), None)
        if below and below[4] and not below[3]:
            c = next((q for q in vs[n:] if not q[3] and not q[4]), None)
            if c:
                return below[1], c[1], "safe"
        if above and above[3] and not above[4]:
            c = next((q for q in reversed(vs[:n]) if q[3] and q[4]), None)
            if c:
                return above[1], c[1], "affected"
    return None

def case(refs, releases, flipped, control, expect):
    """'affected', 'safe' or None for the flipped release, and the evidence. A commit counts only if the control
    shows what both versions of the advisory say about it. Commits that disagree give no answer."""
    commits = [(r, parse(d)) for r in refs[:8] for d in [git_diff(*r)] if d and len(d) < 4_000_000]
    a, b = (release_files(releases[v]) for v in (flipped, control))
    if not commits or a is None or b is None:
        return None, []
    good = ("unfixed",) if expect == "affected" else ("fixed", "absent")
    ev = [{"commit": "/commit/".join(r), flipped: state(c, a), control: state(c, b)} for r, c in commits]
    got = {e[flipped][0] for e in ev if e[control][0] in good} & {"fixed", "unfixed"}
    return ({"fixed": "safe", "unfixed": "affected"}[got.pop()] if len(got) == 1 else None), ev

def stable(releases):
    out = []
    for v, files in releases.items():
        try:
            p = Version(v)
        except InvalidVersion:
            continue
        if files and not p.is_prerelease:
            out.append((p, v))
    return sorted(out)

def calibrate():
    """advisories that never changed: the last affected and the first fixed release have known answers.
    The rules above were chosen on the other half of the packages."""
    load = lambda root: {f[:-5]: os.path.join(p, f) for p, _, fs in os.walk(root) for f in fs}
    old, new, todo, per = load("g0"), load("g1"), [], collections.Counter()
    for i in sorted(set(old) & set(new)):
        x, y = (json.load(open(d[i], encoding="utf-8")) for d in (old, new))
        if x.get("withdrawn") or y.get("withdrawn") or x["affected"] != y["affected"] or len(y["affected"]) != 1:
            continue
        a = y["affected"][0]; name = a["package"]["name"].lower()
        if a["package"]["ecosystem"] != "PyPI" or "CWE-506" in y["database_specific"].get("cwe_ids", []):
            continue
        ev = [e for r in a.get("ranges", []) for e in r["events"]]
        fixed = [e["fixed"] for e in ev if "fixed" in e]; intro = [e["introduced"] for e in ev if "introduced" in e]
        refs = sorted({m for z in y.get("references", []) for m in COMMIT.findall(z["url"])})
        half = int(hashlib.sha256(name.encode()).hexdigest(), 16) % 2
        if len(fixed) == len(intro) == 1 and refs and half == 1 and per[name] < 2:
            per[name] += 1; todo.append((i, name, Version(intro[0]), Version(fixed[0]), refs))
    def one(c):
        i, name, intro, fixed, refs = c
        raw = fetch(f"https://pypi.org/pypi/{name}/json")
        rel = json.loads(raw)["releases"] if raw else {}
        hi = [v for p, v in stable(rel) if p == fixed]; lo = [v for p, v in stable(rel) if intro <= p < fixed]
        if not hi or not lo:
            return i, name, None
        return i, name, case(refs, rel, lo[-1], hi[0], "safe")[0], case(refs, rel, hi[0], lo[-1], "affected")[0]
    n = collections.Counter()
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, todo):
            print(json.dumps(r))
            if len(r) == 4:
                n["last affected release", {"affected": "right", "safe": "wrong"}.get(r[2], "no answer")] += 1
                n["first fixed release", {"safe": "right", "affected": "wrong"}.get(r[3], "no answer")] += 1
    print(len(todo), "advisories,", len(per), "packages", file=sys.stderr)
    for k, v in sorted(n.items()):
        print(*k, v, file=sys.stderr)

if __name__ == "__main__" and sys.argv[1:] == ["calibrate"]:
    calibrate()
