"""Checks of data/world.json (benchmark yields of France, Finland, the United States, the United Kingdom and Japan redistributed by the Riksbank).
The archive kept under data/raw is read again here, the German yields are compared with the copy the main file holds from a separate download,
and the gaps to the official British and Japanese series are judged."""
import csv, datetime as dt, json


def run(D, FAIL, WARN, OK, today, bdays):
    f = D / "world.json"
    if not f.exists(): WARN.append("other markets: no data file, the panel is hidden"); return
    W = json.load(open(f)); series = W.get("series") or []; refs = {r["id"]: r for r in W.get("refs") or []}
    if not series or not refs: FAIL.append("no series or no German reference"); return
    for s in series + list(refs.values()):
        ds, vs = s.get("dates") or [], s.get("values") or []; tag = s.get("id", "?")
        if len(ds) < 250 or len(ds) != len(vs): FAIL.append(f"{tag}: {len(ds)} dates, {len(vs)} values"); continue
        if ds != sorted(set(ds)): FAIL.append(f"{tag}: dates not sorted or duplicated")
        if not all(-1.5 < v < 15 for v in vs): FAIL.append(f"{tag}: a yield outside -1.5 % to 15 %")
        age = bdays(dt.date.fromisoformat(ds[-1]), today)
        if age > 6: FAIL.append(f"{tag}: last value {ds[-1]} is {age} business days old")
        jumps = [(b, round((y - x) * 100, 1)) for (a, x), (b, y) in zip(zip(ds, vs), zip(ds[1:], vs[1:])) if abs(y - x) * 100 > 60]
        if jumps[-3:]: WARN.append(f"other markets {tag}: day moves above 60 bp {jumps[-3:]}")
    for s in series:
        if s.get("ref") not in refs: FAIL.append(f"{s['id']}: German reference {s.get('ref')} is not in the file")
    # the German yields were also downloaded by the main update, in another call: the two copies must agree
    M = json.load(open(D / "market.json")); n = 0
    for t in (5, 10):
        m = next((x for x in M["series"] if x["id"] == f"DE_{t}Y_RB"), None); r = refs.get(f"DE_{t}Y")
        if not m or not r: continue
        a, b = dict(zip(m["dates"], m["values"])), dict(zip(r["dates"], r["values"])); common = sorted(set(a) & set(b))[-500:]
        bad = [d for d in common if abs(a[d] - b[d]) > 0.00051]; n += len(common)
        if len(bad) > 3: FAIL.append(f"DE {t}Y: {len(bad)} of {len(common)} days differ between the two downloads, e.g. {bad[-1]} {a[bad[-1]]} and {b[bad[-1]]}")
    # second reading of the archive
    arch = {}; p = D / "raw" / "riksbank_world.csv"; k = 0
    if p.exists():
        for r in csv.DictReader(open(p)): arch[(r["series"], r["date"])] = float(r["value"])
        for s in series:
            key = (f"{s['country']}GVB{s['tenor']}Y", s["dates"][-1])
            if key not in arch or abs(arch[key] - s["values"][-1]) > 0.00006: FAIL.append(f"{s['id']}: last value {s['values'][-1]} is not the one of the archive ({arch.get(key)})")
            k += 1
    else: WARN.append("other markets: archive of the Riksbank yields not kept")
    ch = W.get("checks") or []
    for c in ch:
        if c["id"].startswith("FR_"):          # a closing level against an index taken at 11:00: the gap of a day can be large, the average must stay small
            if abs(c["mean_bp"]) > 8: WARN.append(f"other markets {c['id']}: {c['mean_bp']:+.1f} bp on average from the {c['against']} over {c['days']} days")
            continue
        if abs(c["mean_bp"]) > 15 or c["max_bp"] > 40 or c["corr"] < 0.8:
            WARN.append(f"other markets {c['id']}: {c['mean_bp']:+.1f} bp on average and {c['max_bp']} bp at most from the {c['against']} over {c['days']} days, correlation of daily changes {c['corr']}")
    if not FAIL:
        OK.append(f"other markets to {W.get('asof')}: {len(series)} series since {min(s['dates'][0] for s in series)}, {k} last values read again from the archive, German yields equal to the main download on {n} days; "
                  + ("official comparisons: " + "; ".join(f"{c['id']} {c['mean_bp']:+.1f} bp on average, {c['max_bp']} bp at most, {c['days']} days" for c in ch) if ch else "no official comparison in this run"))
