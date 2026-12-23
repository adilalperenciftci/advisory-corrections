import collections, json, os

def load(root):
    out = {}
    for path, _, files in os.walk(root):
        for f in files:
            if f.endswith(".json"):
                out[f[:-5]] = json.load(open(os.path.join(path, f), encoding="utf-8"))
    return out

def norm(adv):
    out = {}
    for a in adv.get("affected") or []:
        key = (a["package"]["ecosystem"], a["package"]["name"].lower())
        last = (a.get("database_specific") or {}).get("last_known_affected_version_range")
        for r in a.get("ranges") or []:
            ev = [next(iter(e.items())) for e in r["events"]]
            ev = [(t, "0" if v in ("0", "0.0.0") else v) for t, v in ev]
            if last and not any(t in ("fixed", "last_affected") for t, _ in ev):
                ev.append(("last_known", last.replace(" ", "")))
            out.setdefault(key, set()).add(tuple(ev))
        for v in a.get("versions") or []:
            out.setdefault(key, set()).add((("version", v),))
    return out

old, new = load("g0"), load("g1")
total, changed, eligible, n = collections.Counter(), collections.Counter(), 0, 0
for i, a in old.items():
    if a.get("withdrawn") or i not in new:
        continue
    eligible += 1
    x, y = norm(a), norm(new[i])
    ecosystems = {k[0] for k in x}
    total.update(ecosystems)
    if x != y:
        n += 1
        changed.update(ecosystems)
print("eligible", eligible, "changed", n)
print("PyPI", total["PyPI"], "changed", changed["PyPI"])
