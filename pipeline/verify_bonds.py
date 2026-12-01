"""Checks of data/bonds.json (German bonds one by one against the Bundesbank curve), with a second calculation written apart from pipeline/bonds.py.

The second calculation reads the two archives the update keeps (data/raw/bbk_bond_prices.csv: clean price, dirty price and yield of each bond as
published; data/raw/bbk_svensson.csv: the six curve parameters of each day) and redoes, for the latest day of every bond and one day in ten of its
history: the first coupon period, the yield of the dirty price, the price the curve gives the bond and its yield. It is built another way on each
step: the first period comes from the interest start date implied by the accrued interest, the schedule runs forward from it, discount factors are
exponentials of logarithms, and yields are found by Newton's method instead of bisection."""
import csv, datetime as dt, json, math


def _back(d, k):
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12); m += 1; day = d.day
    while True:
        try: return dt.date(y, m, day)
        except ValueError: day -= 1


def _vd(day):
    d = dt.date.fromisoformat(day); n = 2
    while n:
        d += dt.timedelta(days=1); n -= d.weekday() < 5
    return d


def _zero(q, t):
    b0, b1, b2, b3, t1, t2 = q; x1, x2 = t / t1, t / t2
    return b0 + (b1 + b2) * (-math.expm1(-x1)) / x1 - b2 * math.exp(-x1) + b3 * ((-math.expm1(-x2)) / x2 - math.exp(-x2))


def _newton(flows, target):
    """Yield in % such that the flows [(periods, amount)] are worth target. Newton on the log of the discount factor; None when it does not settle."""
    y = 0.03
    for _ in range(80):
        f = sum(a * math.exp(-t * math.log1p(y)) for t, a in flows) - target
        g = sum(-t * a * math.exp(-(t + 1) * math.log1p(y)) for t, a in flows)
        if g == 0: return None
        step = f / g; y -= step
        if not -0.9 < y < 5: return None
        if abs(step) < 1e-13: return y * 100
    return None


def second(coupon, mat, day, clean, dirty, ren, q):
    """(yield of the dirty price, fitted yield, shape) by the second calculation, or None when no shape gives the published yield within 0.3 bp."""
    vd = _vd(day); dates = []; d = mat; k = 0
    while d > vd: dates.append(d); k += 1; d = _back(mat, 12 * k)
    dates.reverse(); nxt, prev = dates[0], d                                  # d is now the last regular date on or before the value date
    per = (nxt - prev).days; ai = dirty - clean; reg = coupon * (vd - prev).days / per
    cands = [("regular", [coupon] * len(dates))]
    if coupon > 0 and abs(ai - reg) > 0.004:
        # interest start implied by the accrued interest, counted in years of the running period from the value date backwards
        years_run = ai / coupon; to_next = (nxt - vd).days / per
        if ai < reg and len(dates) > 1:
            a = [0.0] + [coupon] * (len(dates) - 1); a[1] += coupon * (years_run + to_next); cands.append(("long first coupon", a))
            b = [coupon] * len(dates); b[0] = coupon * (years_run + to_next); cands.append(("short first coupon", b))
        elif ai > reg:
            a = [coupon] * len(dates); a[0] = coupon * (years_run + to_next); cands.append(("long first coupon", a))
    w = (nxt - vd).days / per; best = None
    for name, amounts in cands:
        fl = [(w + j, amt + (100.0 if j == len(dates) - 1 else 0.0)) for j, amt in enumerate(amounts) if amt or j == len(dates) - 1]
        y = _newton(fl, dirty)
        if y is not None and (best is None or abs(y - ren) < abs(best[0] - ren)): best = (y, name, [(dates[round(t - w)], amt, t) for t, amt in fl])
    if best is None or abs(best[0] - ren) * 100 > 0.3: return None
    y, name, fl = best
    pm = sum(amt * math.exp(-((dd - vd).days / 365.25) * math.log1p(_zero(q, (dd - vd).days / 365.25) / 100)) for dd, amt, _ in fl)
    ym = _newton([(t, amt) for _, amt, t in fl], pm)
    return None if ym is None else (y, ym, name)


def run(D, FAIL, WARN, OK, today, bdays):
    f = D / "bonds.json"
    if not f.exists(): WARN.append("German bonds against the curve: no data file, the section is hidden"); return
    B = json.load(open(f)); rows = B.get("bonds") or []; days = B.get("dates") or []
    if len(rows) < 10: FAIL.append(f"{len(rows)} bonds"); return
    if days != sorted(set(days)): FAIL.append("dates not sorted or duplicated"); return
    in_dates = [p["date"] for p in B.get("poor") or [] if p["date"] in days]
    if in_dates: FAIL.append(f"days marked as poor fits of the curve are in the history: {in_dates[:4]}"); return
    age = bdays(dt.date.fromisoformat(B["asof"]), today)
    if age > 6: FAIL.append(f"latest day {B['asof']} is {age} business days old")
    live = [r for r in rows if r["date"] == B["asof"]]
    if len(live) < 10: FAIL.append(f"only {len(live)} bonds on {B['asof']}")
    fp, fq = D / "raw" / "bbk_bond_prices.csv", D / "raw" / "bbk_svensson.csv"
    if not fp.exists() or not fq.exists(): FAIL.append("the archives of bond prices or of curve parameters are missing: nothing can be recomputed"); return
    px = {}
    for r in csv.DictReader(open(fp)): px[(r["isin"], r["date"])] = (float(r["clean"]), float(r["dirty"]), float(r["yield"]))
    par = {r[0]: [float(x) for x in r[1:]] for r in (ln.strip().split(";") for ln in open(fq) if ln[:1].isdigit())}
    n = 0; worst_fit = worst_res = worst_gap = 0.0; isins = set()
    for r in rows:
        if r["isin"] in isins: FAIL.append(f"{r['isin']} listed twice"); return
        isins.add(r["isin"]); H, Y = r.get("resid_hist") or [], r.get("yld_hist") or []
        if len(H) != len(days) or len(Y) != len(days): FAIL.append(f"{r['isin']}: history of {len(H)} and {len(Y)} values for {len(days)} dates"); return
        if r["date"] not in days or H[days.index(r["date"])] is None or abs(H[days.index(r["date"])] - r["resid"]) > 0.006: FAIL.append(f"{r['isin']}: the figure of {r['date']} is not the last point of its history"); return
        if any(x is not None for x in H[days.index(r["date"]) + 1:]): FAIL.append(f"{r['isin']}: history goes beyond its stated date"); return
        if not all(-60 < x < 60 for x in H if x is not None): FAIL.append(f"{r['isin']}: a residual beyond 60 bp"); return
        mat = dt.date.fromisoformat(r["maturity"]); have = [i for i, x in enumerate(H) if x is not None]
        for i in sorted(set(have[::10] + have[-1:])):
            d = days[i]; p = px.get((r["isin"], d)); q = par.get(d)
            if p is None or q is None: FAIL.append(f"{r['isin']} {d}: no archived price or no curve parameters for a day that has a figure"); return
            s = second(r["coupon"], mat, d, p[0], p[1], p[2], q)
            if s is None: FAIL.append(f"{r['isin']} {d}: the second calculation finds no first-coupon shape that gives the published yield"); return
            y, ym, name = s; res = (y - ym) * 100; n += 1
            worst_res = max(worst_res, abs(res - H[i])); worst_gap = max(worst_gap, abs(y - p[2]) * 100)
            if abs(res - H[i]) > 0.03: FAIL.append(f"{r['isin']} {d}: residual {H[i]} bp in the file, {res:.3f} bp by the second calculation ({name})"); return
            if abs(Y[i] - p[2]) > 0.00006: FAIL.append(f"{r['isin']} {d}: yield {Y[i]} in the file, {p[2]} in the archive of published yields"); return
            if i == have[-1]:
                worst_fit = max(worst_fit, abs(ym - r["fitted"]) * 100)
                if abs(ym - r["fitted"]) * 100 > 0.03 or name != r["shape"]: FAIL.append(f"{r['isin']}: fitted yield {r['fitted']} ({r['shape']}) in the file, {ym:.4f} ({name}) by the second calculation"); return
    if not live: return
    rms = math.sqrt(sum(r["resid"] ** 2 for r in live) / len(live)); mean = sum(r["resid"] for r in live) / len(live)
    if rms > 6 or abs(mean) > 4: WARN.append(f"German bonds against the curve: residuals of {mean:+.1f} bp on average and {rms:.1f} bp root mean square on {B['asof']}, more than a curve fitted on these bonds should leave")
    if not FAIL:
        top = sorted(live, key=lambda r: r["resid"])
        OK.append(f"German bonds against the curve on {B['asof']}: {len(live)} bonds, {len(days)} days ({len(B.get('poor') or [])} more left out for a poor fit of the curve); {n} figures recomputed by a second calculation, residual within {worst_res:.3f} bp and fitted yield within {worst_fit:.3f} bp; "
                  f"yield of the dirty price within {worst_gap:.3f} bp of the published yield; residual {mean:+.2f} bp on average, {rms:.2f} bp root mean square; richest {top[0]['name']} {top[0]['resid']:+.1f} bp, cheapest {top[-1]['name']} {top[-1]['resid']:+.1f} bp")
