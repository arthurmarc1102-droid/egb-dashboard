"""German Federal bonds one by one against the Bundesbank curve: writes data/bonds.json and keeps data/raw/bbk_bond_prices.csv.

Two publications of the Deutsche Bundesbank are put side by side:
  - the daily reference price, dirty price and yield of each listed Federal security (series BBSSY, by ISIN);
  - the six parameters of its estimated curve of the same day (series BBSIS, item ZST), which give a zero-coupon rate at any term.
For a bond and a day, the cash flows of the bond are discounted on the curve: that is the price the curve gives the bond, and the yield at that price is
its fitted yield. Rich / cheap = published yield minus fitted yield, in bp: positive when the bond yields more than the curve says (cheap), negative when
it yields less (rich). Both figures come from one publisher and one time of day, so nothing here mixes two fixings.

Which bonds: every nominal German bond auctioned since 2015 that has not matured (archive of the Finanzagentur results) and every German bond of a
Eurex deliverable basket. Inflation-linked bonds are left to the inflation module. A bond with less than half a year to run is left out: the curve is
not estimated on such short terms.

First coupon. German bonds pay once a year, and a new bond pays its first coupon late: the first regular date is skipped and the first payment, made
a year later, carries the interest of the whole period. The terms of issue are not in the files read here, so the first period is read from the accrued
interest the Bundesbank publishes (dirty price minus clean price), in three possible shapes: a regular schedule, a first coupon still to come that is
long, or a short one. The shape kept is the one whose yield, computed here from the dirty price, is the published yield; a day on which none of them
gives the published yield within 0.3 bp is left out and counted. On 1 Dec 2026, over 25 bonds and 47 days, the yield computed this way stood within
0.01 bp of the published one.
"""
import csv, datetime as dt, json, math, pathlib, re, statistics, time

ARCHIVE = "bbk_bond_prices.csv"
KEEP_DAYS = 250           # trading days of history kept per bond
MIN_YEARS = 0.5           # shortest term to maturity shown
YIELD_TOL = 0.3           # bp: a day is kept when the yield computed from the dirty price is the published yield within this
EPS_AI = 0.004            # price points: accrued interest further than this from the regular schedule means a first coupon period
Z_MIN = 20                # observations needed for a z-score
KINDS = ("Schatz", "Bobl", "Bund", "Green")
SV = ("B0", "B1", "B2", "B3", "T1", "T2")


def months_back(d, k):
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12); m += 1; day = d.day
    while True:
        try: return dt.date(y, m, day)
        except ValueError: day -= 1


def zero(q, t):
    """Zero-coupon rate in % at t years from the Svensson parameters of the Bundesbank."""
    a, b = t / q["T1"], t / q["T2"]; ea, eb = math.exp(-a), math.exp(-b)
    return q["B0"] + q["B1"] * (1 - ea) / a + q["B2"] * ((1 - ea) / a - ea) + q["B3"] * ((1 - eb) / b - eb)


def universe(auctions_csv, deliverables_csv, today):
    """[{isin, kind, coupon, maturity (date), name}] sorted by maturity. Terms come from the name of the line in the auction archive
    ("Bund 2.60% 15 Aug 2035") or from the Eurex basket file (coupon and maturity columns)."""
    out = {}
    if pathlib.Path(auctions_csv).exists():
        for r in csv.DictReader(open(auctions_csv)):
            m = re.match(r"(\w+) ([\d.]+)% (\d{1,2} \w{3} \d{4})$", r.get("security", "").strip())
            if not m or m.group(1) not in KINDS or not r.get("isin"): continue
            mat = dt.datetime.strptime(m.group(3), "%d %b %Y").date()
            out[r["isin"]] = dict(isin=r["isin"], kind=m.group(1), coupon=float(m.group(2)), maturity=mat)
    if pathlib.Path(deliverables_csv).exists():
        for line in open(deliverables_csv):
            p = line.strip().split(";")
            if len(p) != 5 or line.startswith("#") or not p[1].startswith("DE"): continue
            try: mat = dt.datetime.strptime(p[3], "%d.%m.%Y").date(); cpn = float(p[2])
            except ValueError: continue
            if p[1] not in out: out[p[1]] = dict(isin=p[1], kind="Bund", coupon=cpn, maturity=mat)
    keep = [b for b in out.values() if (b["maturity"] - today).days > MIN_YEARS * 365.25]
    for b in keep: b["name"] = f"{b['kind']} {b['coupon']:.2f}% {b['maturity']:%d %b %Y}"
    return sorted(keep, key=lambda b: (b["maturity"], b["isin"]))


def shapes(coupon, mat, vd, ai):
    """Possible cash flows of the bond after the value date, by shape of the first coupon period: {shape: [(date, amount, periods from the value date)]}.
    Time is counted the way a yield is quoted: the fraction of the running coupon period, actual/actual, then one per year."""
    k = 0
    while months_back(mat, 12 * (k + 1)) > vd: k += 1
    nxt, prev = months_back(mat, 12 * k), months_back(mat, 12 * (k + 1)); w = (nxt - vd).days / (nxt - prev).days; reg = coupon * (1 - w)
    base = [(months_back(mat, 12 * (k - j)), coupon + (100.0 if j == k else 0.0), w + j) for j in range(k + 1)]
    out = {"regular": base}
    if coupon > 0:
        if ai < reg - EPS_AI and k >= 1:           # interest began after the last regular date: the bond is in its first period
            stub = ai / coupon + w                 # length of that first period up to the next regular date, in years
            out["long first coupon"] = [(d, a + coupon * stub, t) if j == 1 else (d, a, t) for j, (d, a, t) in enumerate(base) if j >= 1]
            out["short first coupon"] = [(d, coupon * stub + (100.0 if k == 0 else 0.0), t) if j == 0 else (d, a, t) for j, (d, a, t) in enumerate(base)]
        if ai > reg + EPS_AI:                      # interest has run since before the last regular date, which paid nothing: second year of a long first coupon
            out["long first coupon"] = [(d, a + (ai - reg), t) if j == 0 else (d, a, t) for j, (d, a, t) in enumerate(base)]
    return out


def yield_of(flows, dirty):
    """Yield in %, annual compounding, of cash flows [(date, amount, periods)] at a dirty price. None outside -5 % to 50 %."""
    pv = lambda y: sum(a / (1 + y) ** t for _, a, t in flows); lo, hi = -0.05, 0.5
    if not pv(hi) < dirty < pv(lo): return None
    for _ in range(64):
        mid = (lo + hi) / 2
        if pv(mid) > dirty: lo = mid
        else: hi = mid
    return (lo + hi) / 2 * 100


def curve_price(q, flows, vd):
    """Dirty price the curve gives to cash flows: each one discounted at the zero-coupon rate of its term, compounded once a year. Terms in years of 365.25 days from the value date."""
    pv = 0.0
    for d, a, _ in flows:
        t = (d - vd).days / 365.25; pv += a * (1 + zero(q, t) / 100) ** -t
    return pv


def regular_accrued(coupon, mat, vd):
    """Accrued interest of the regular schedule on the value date, actual/actual within the coupon period."""
    k = 0
    while months_back(mat, 12 * (k + 1)) > vd: k += 1
    nxt, prev = months_back(mat, 12 * k), months_back(mat, 12 * (k + 1)); return coupon * (vd - prev).days / (nxt - prev).days


def point(bond, px, q, vd):
    """One bond on one day: dict(yld, fitted, resid, shape, gap) or None. px: {"KCP", "KDP", "REN"}; q: curve parameters of the day.
    Without a dirty price (the Bundesbank publishes it since 1 June 2022 only) the regular schedule alone is tried, with its own accrued interest:
    the published yield still decides whether the bond-day is kept, so a bond in its first coupon period is left out on those days."""
    dirty = px.get("KDP")
    if dirty is None:
        ai = regular_accrued(bond["coupon"], bond["maturity"], vd); dirty = px["KCP"] + ai; H = {"regular": shapes(bond["coupon"], bond["maturity"], vd, ai)["regular"]}
    else: H = shapes(bond["coupon"], bond["maturity"], vd, dirty - px["KCP"])
    best = None
    for name, fl in H.items():
        y = yield_of(fl, dirty)
        if y is not None and (best is None or abs(y - px["REN"]) < abs(best[1] - px["REN"])): best = (name, y, fl)
    if best is None or abs(best[1] - px["REN"]) * 100 > YIELD_TOL: return None
    name, y, fl = best; pm = curve_price(q, fl, vd); ym = yield_of(fl, pm)
    if ym is None: return None
    return dict(yld=px["REN"], fitted=ym, resid=(y - ym) * 100, shape=name, gap=(y - px["REN"]) * 100, clean=px["KCP"], dirty=dirty, model=pm)


def read_archive(path):
    out = {}
    if pathlib.Path(path).exists():
        for r in csv.DictReader(open(path)):
            try: out.setdefault(r["isin"], {})[r["date"]] = dict(KCP=float(r["clean"]), KDP=float(r["dirty"]), REN=float(r["yield"]))
            except (KeyError, ValueError): continue
    return out


FIT_FILE = "bbk_curve_fit.csv"
FIT_MIN_BONDS = 8         # bonds needed on a day to judge the curve of that day
FIT_MEAN = 3.0            # bp: a curve that stands this far from its bonds on average ...
FIT_RMS = 7.0             # ... or this far in root mean square is not used


def load_prices(bond_prices, raw_dir, log, today=None, sleep=time.sleep):
    """(bonds, {isin: {date: {"KCP", "KDP", "REN"}}}): the archive of prices completed by the downloads of this run, limited to the window kept.
    bond_prices(isin, start, end) is the Bundesbank download of the main script."""
    today = today or dt.date.today(); raw_dir = pathlib.Path(raw_dir)
    bonds = universe(raw_dir / "auctions_de.csv", raw_dir / "eurex_deliverables.csv", today)
    if len(bonds) < 10: raise RuntimeError(f"only {len(bonds)} German bonds found in the auction and basket files")
    arch = read_archive(raw_dir / ARCHIVE); start = (today - dt.timedelta(days=int(KEEP_DAYS * 1.5))).isoformat(); failed = []
    for b in bonds:
        have = arch.get(b["isin"], {})
        # a bond whose archive already covers the window only needs the last weeks again; any other one is asked for the whole window
        covered = len(have) >= 30 and (dt.date.fromisoformat(min(have)) - dt.date.fromisoformat(start)).days <= 10
        since = (today - dt.timedelta(days=21)).isoformat() if covered else start
        try:
            got = bond_prices(b["isin"], since, today.isoformat())
            for d, v in got.items():
                if all(k in v for k in ("KCP", "KDP", "REN")): have[d] = dict(KCP=v["KCP"], KDP=v["KDP"], REN=v["REN"])
        except Exception as e: failed.append(f"{b['isin']} ({e!r})"[:90])
        arch[b["isin"]] = {d: v for d, v in have.items() if d >= start}
        sleep(0.15)
    if failed: log(f"  German bonds: {len(failed)} price downloads failed, archive used for them: {failed[:4]}")
    with open(raw_dir / ARCHIVE, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["isin", "date", "clean", "dirty", "yield"])
        for b in bonds:
            for d in sorted(arch.get(b["isin"], {})):
                v = arch[b["isin"]][d]; w.writerow([b["isin"], d, v["KCP"], v["KDP"], v["REN"]])
    return bonds, arch


def all_points(bonds, arch, params, value_date):
    """{isin: {date: point}} for every day of the window that has a price and curve parameters (see point). A bond-day that cannot be computed holds None."""
    days = sorted({d for b in bonds for d in arch.get(b["isin"], {}) if d in params})[-KEEP_DAYS:]; vds = {d: value_date(d) for d in days}; out = {}
    for b in bonds:
        px = arch.get(b["isin"], {}); row = {}
        for d in days:
            if d in px and (b["maturity"] - vds[d]).days > MIN_YEARS * 365.25: row[d] = point(b, px[d], params[d], vds[d])
        out[b["isin"]] = row
    return days, vds, out


def fit_of_days(days, pts):
    """{date: (bonds, mean, root mean square, median absolute value)} of yield minus fitted yield, in bp, over the bonds computed that day."""
    out = {}
    for d in days:
        v = [row[d]["resid"] for row in pts.values() if row.get(d) is not None]
        if v: out[d] = (len(v), statistics.mean(v), math.sqrt(sum(x * x for x in v) / len(v)), statistics.median(abs(x) for x in v))
    return out


def read_fit(path):
    out = {}
    if pathlib.Path(path).exists():
        for ln in open(path):
            p = ln.strip().split(";")
            if len(p) == 5 and p[0][:1].isdigit(): out[p[0]] = (int(p[1]), float(p[2]), float(p[3]), float(p[4]))
    return out


def write_fit(path, fit):
    with open(path, "w") as f:
        f.write("# Fit of the Bundesbank curve on German bonds, by day: bonds, mean and root mean square of (published yield - yield on the curve) in bp, median absolute value\n"
                "date;bonds;mean_bp;rms_bp;median_abs_bp\n")
        for d in sorted(fit): n, mu, rms, med = fit[d]; f.write(f"{d};{n};{mu:.3f};{rms:.3f};{med:.3f}\n")


def poor_days(fit):
    """Days on which the published curve does not describe the bonds it is estimated on: enough bonds to judge, and a mean or a root mean square beyond the limits.
    Measured on 1,148 days from June 2022 to December 2026: the mean stands at 0.12 bp in absolute value on a median day and below 2.5 bp on 99 days in 100;
    the root mean square at 3.2 bp on a median day and below 6.3 bp on 99 days in 100. Ten days are beyond the limits."""
    return {d for d, (n, mu, rms, _) in fit.items() if n >= FIT_MIN_BONDS and (abs(mu) > FIT_MEAN or rms > FIT_RMS)}


def curve_fit(bond_prices, params, value_date, log, raw_dir, today=None, sleep=time.sleep):
    """First half of the work, run before the German yields are written: prices, every bond-day of the window, and the fit of the curve of each day.
    Updates data/raw/bbk_curve_fit.csv (days outside the window keep the figures already there). Returns a state for build() and the set of poor days."""
    raw_dir = pathlib.Path(raw_dir); bonds, arch = load_prices(bond_prices, raw_dir, log, today, sleep)
    days, vds, pts = all_points(bonds, arch, params, value_date)
    if not days: raise RuntimeError("no day has both bond prices and curve parameters")
    fit = read_fit(raw_dir / FIT_FILE); fit.update(fit_of_days(days, pts)); write_fit(raw_dir / FIT_FILE, fit); poor = poor_days(fit)
    recent = sorted(d for d in poor if d >= days[0])
    log(f"  German curve against its bonds: {len(fit)} days judged since {min(fit)}, {len(poor)} poor fits in all" + (f"; in the last {len(days)} days: " + ", ".join(f"{d} ({fit[d][1]:+.1f} bp on average, {fit[d][2]:.1f} bp root mean square, {fit[d][0]} bonds)" for d in recent) if recent else ""))
    return dict(bonds=bonds, days=days, vds=vds, pts=pts, fit=fit, poor=poor)


def build(state, log, ctd=None):
    """Second half: the file of the Bonds screen from the state of curve_fit(). A day whose curve is a poor fit is left out of every history.
    ctd: {isin: "label of the future"} for the bonds that are cheapest to deliver today."""
    bonds, pts, poor = state["bonds"], state["pts"], state["poor"]; days = [d for d in state["days"] if d not in poor]; vds = state["vds"]
    if not days: raise RuntimeError("no usable day")
    first = days[0]; rows = []; skipped = 0; worst_gap = 0.0
    for b in bonds:
        row = pts.get(b["isin"], {}); res, yld, last = [], [], None
        for d in days:
            p = row.get(d)
            if d in row and p is None: skipped += 1
            res.append(None if p is None else round(p["resid"], 2)); yld.append(None if p is None else round(p["yld"], 4))
            if p is not None: last = (d, p); worst_gap = max(worst_gap, abs(p["gap"]))
        if last is None: continue
        d, p = last; vals = [x for x in res if x is not None]; k = len(vals)
        back = lambda n: (round(vals[-1] - vals[-1 - n], 2) if k > n else None)
        mu, sd = (statistics.mean(vals), statistics.stdev(vals)) if k >= Z_MIN else (None, None)
        rows.append(dict(isin=b["isin"], name=b["name"], kind=b["kind"], coupon=b["coupon"], maturity=b["maturity"].isoformat(),
                         years=round((b["maturity"] - vds[d]).days / 365.25, 2), date=d, price=round(p["clean"], 3), dirty=round(p["dirty"], 4), yld=round(p["yld"], 4),
                         fitted=round(p["fitted"], 4), resid=round(p["resid"], 2), d1=back(1), d5=back(5), n=k,
                         z=None if not sd else round((vals[-1] - mu) / sd, 2), mean=None if mu is None else round(mu, 2), lo=round(min(vals), 2), hi=round(max(vals), 2),
                         pct=None if k < Z_MIN else round(100 * sum(v < vals[-1] for v in vals) / k, 0), shape=p["shape"], ctd=(ctd or {}).get(b["isin"]),
                         resid_hist=res, yld_hist=yld))
    asof = max(r["date"] for r in rows); live = [r for r in rows if r["date"] == asof]
    if len(live) < 10: raise RuntimeError(f"only {len(live)} bonds have a price and a curve on {asof}")
    rms = math.sqrt(statistics.mean(r["resid"] ** 2 for r in live)); mean = statistics.mean(r["resid"] for r in live)
    out_days = sorted(d for d in poor if state["days"][0] <= d <= state["days"][-1]); fit = state["fit"]
    log(f"German bonds against the curve on {asof}: {len(live)} bonds of {len(bonds)} listed, {len(days)} days since {first}; residual {mean:+.2f} bp on average, {rms:.2f} bp root mean square; "
        f"yield computed from the dirty price within {worst_gap:.3f} bp of the published one; {skipped} bond-days left out (no first-coupon shape gives the published yield); "
        f"{len(out_days)} days left out for a poor fit of the curve")
    note = ("Each German bond against the curve the Bundesbank estimates the same day. Fitted yield: the cash flows of the bond are discounted at the zero-coupon rates of the curve "
            "(six published parameters, rates compounded once a year) and the yield of that price is taken. Rich / cheap = published yield minus fitted yield, in bp: "
            "positive, the bond yields more than the curve says (cheap); negative, less (rich). Prices, yields and curve are Bundesbank figures of one time of day, around midday. "
            "A curve of six parameters cannot pass through every bond: a residual of 2 or 3 bp is the usual size, and bonds that are cheapest to deliver into a future, "
            "green bonds and very low coupons stand away from it for known reasons. The z-score reads the residual of today against its own history, which is what a relative value screen looks at. "
            "A new bond pays a long first coupon: its first period is read from the published accrued interest, and a day on which the yield computed here is not the published yield is left out.")
    return dict(asof=asof, sources=["bbk_prices", "bbk_curve"], note=note, dates=days, first=first, tolerance_bp=YIELD_TOL,
                poor=[dict(date=d, bonds=fit[d][0], mean_bp=round(fit[d][1], 1), rms_bp=round(fit[d][2], 1)) for d in out_days], limits=dict(mean_bp=FIT_MEAN, rms_bp=FIT_RMS, bonds=FIT_MIN_BONDS),
                stats=dict(bonds=len(live), mean_bp=round(mean, 2), rms_bp=round(rms, 2), skipped=skipped, worst_yield_gap_bp=round(worst_gap, 4)), bonds=rows)


def write(obj, path):
    """indent=1, the two history arrays of each bond on one line each."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@array-{len(held) - 1}@@"
    txt = json.dumps(dict(obj, dates=hold(obj["dates"]), bonds=[dict(b, resid_hist=hold(b["resid_hist"]), yld_hist=hold(b["yld_hist"])) for b in obj["bonds"]]), indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)
