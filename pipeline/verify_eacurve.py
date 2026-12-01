"""Checks of data/eacurve.json (euro area yield curves of the ECB). Second implementation: the discount factor is not taken from the closed form
of the spot rate but from the integral of the instantaneous forward rate (Simpson's rule), d(t) = exp(-integral of f from 0 to t);
par yields and forward rates of the last days are recomputed from it with the parameters kept in the file."""
import datetime as dt, json, math


def fwd(p, t):
    if t <= 0: return p["BETA0"] + p["BETA1"]
    a, b = t / p["TAU1"], t / p["TAU2"]
    return p["BETA0"] + p["BETA1"] * math.exp(-a) + p["BETA2"] * a * math.exp(-a) + p["BETA3"] * b * math.exp(-b)


def disc(p, t, n=600):
    """exp(-integral of the forward curve), Simpson on n (even) steps."""
    h = t / n; s = fwd(p, 0) + fwd(p, t) + sum((4 if i % 2 else 2) * fwd(p, i * h) for i in range(1, n))
    return math.exp(-s * h / 3 / 100)


def run(D, FAIL, WARN, OK, today, bdays):
    f = D / "eacurve.json"
    if not f.exists(): WARN.append("euro area curves: no data file, the panels are hidden"); return
    E = json.load(open(f)); curves = E.get("curves") or []
    if {c.get("code") for c in curves} != {"AAA", "ALL"}: FAIL.append(f"curves {[c.get('code') for c in curves]} instead of AAA and ALL"); return
    worst = n = 0
    for c in curves:
        tag = f"curve {c['code']}"; ds = c.get("dates") or []
        if len(ds) < 2000 or ds != sorted(set(ds)): FAIL.append(f"{tag}: {len(ds)} dates, or dates not sorted"); continue
        age = bdays(dt.date.fromisoformat(ds[-1]), today)
        if age > 6: FAIL.append(f"{tag}: last day {ds[-1]} is {age} business days old")
        for group in ("par", "forward"):
            for k, v in (c.get(group) or {}).items():
                if len(v) != len(ds): FAIL.append(f"{tag} {group} {k}: {len(v)} values for {len(ds)} dates")
                elif not all(-2 < x < 15 for x in v): FAIL.append(f"{tag} {group} {k}: a rate outside -2 % to 15 %")
        for d, p in (c.get("params") or {}).items():
            if d not in ds: FAIL.append(f"{tag}: parameters of {d}, a date that is not in the series"); continue
            i = ds.index(d); dfs = {}
            def df(t):
                if t not in dfs: dfs[t] = disc(p, t)
                return dfs[t]
            for T, v in c["par"].items():
                T = int(T); mine = 100 * (1 - df(T)) / sum(df(k) for k in range(1, T + 1)); gap = abs(mine - v[i]) * 100; worst = max(worst, gap); n += 1
                if gap > 0.02: FAIL.append(f"{tag} par {T}Y on {d}: {v[i]} in the file, {mine:.4f} by the second calculation")
            for k, v in c["forward"].items():
                s, a = (int(x) for x in k[:-1].split("Y")); mine = 100 * ((df(s) / df(s + a)) ** (1 / a) - 1); gap = abs(mine - v[i]) * 100; worst = max(worst, gap); n += 1
                if gap > 0.02: FAIL.append(f"{tag} forward {k} on {d}: {v[i]} in the file, {mine:.4f} by the second calculation")
        snap = (c.get("snapshot") or {}).get("last")
        if not snap or snap.get("date") != ds[-1]: FAIL.append(f"{tag}: the snapshot is not the last day")
        elif len(snap["par"]) != len(E.get("grid") or []) or len(snap["zero"]) != len(E["grid"]): FAIL.append(f"{tag}: snapshot and grid of different lengths")
        else:
            for t, v in zip(E["grid"], snap["par"]):
                if v is not None and str(int(t)) in c["par"] and abs(v - c["par"][str(int(t))][-1]) > 1e-9: FAIL.append(f"{tag}: snapshot par {t}Y {v} is not the last value of the series")
    for k in E.get("checks") or []:
        if k["worst_bp"] > 0.05: FAIL.append(f"curve {k['curve']}: {k['worst_bp']} bp away from the rates the ECB publishes")
    if len(E.get("checks") or []) != 2: FAIL.append("no comparison with the rates the ECB publishes")
    # reading against the German par yield of the site: same order of magnitude, not an equality (the AAA curve holds more than Germany)
    M = json.load(open(D / "market.json")); de = next((x for x in M["series"] if x["id"] == "DE_10Y"), None); aaa = next(c for c in curves if c["code"] == "AAA")
    note = ""
    if de and not FAIL:
        a = dict(zip(aaa["dates"], aaa["par"]["10"])); pairs = [(d, (a[d] - v) * 100) for d, v in zip(de["dates"], de["values"]) if d in a][-250:]
        if pairs:
            mean = sum(g for _, g in pairs) / len(pairs)
            note = f"; AAA 10-year par yield {mean:+.1f} bp from the Bundesbank German one on average over {len(pairs)} days ({pairs[-1][1]:+.1f} bp on {pairs[-1][0]})"
            if abs(mean) > 25: WARN.append(f"euro area curves: AAA 10-year par yield {mean:+.1f} bp from the German one on average")
    if not FAIL:
        ch = E["checks"]
        OK.append(f"euro area curves to {E.get('asof')}: 2 curves since {curves[0]['dates'][0]}, {sum(k['figures'] for k in ch)} rates of the ECB recomputed within {max(k['worst_bp'] for k in ch):.4f} bp, "
                  f"{n} par yields and forward rates of the last days within {worst:.4f} bp of a second calculation" + note)
