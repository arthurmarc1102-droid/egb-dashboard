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


def point(bond, px, q, vd):
    """One bond on one day: dict(yld, fitted, resid, shape, gap) or None. px: {"KCP", "KDP", "REN"}; q: curve parameters of the day."""
    ai = px["KDP"] - px["KCP"]; H = shapes(bond["coupon"], bond["maturity"], vd, ai); best = None
    for name, fl in H.items():
        y = yield_of(fl, px["KDP"])
        if y is not None and (best is None or abs(y - px["REN"]) < abs(best[1] - px["REN"])): best = (name, y, fl)
    if best is None or abs(best[1] - px["REN"]) * 100 > YIELD_TOL: return None
    name, y, fl = best; pm = curve_price(q, fl, vd); ym = yield_of(fl, pm)
    if ym is None: return None
    return dict(yld=px["REN"], fitted=ym, resid=(y - ym) * 100, shape=name, gap=(y - px["REN"]) * 100, clean=px["KCP"], dirty=px["KDP"], model=pm)


def read_archive(path):
    out = {}
    if pathlib.Path(path).exists():
        for r in csv.DictReader(open(path)):
            try: out.setdefault(r["isin"], {})[r["date"]] = dict(KCP=float(r["clean"]), KDP=float(r["dirty"]), REN=float(r["yield"]))
            except (KeyError, ValueError): continue
    return out


def build(bond_prices, params, value_date, log, raw_dir, today=None, sleep=time.sleep, ctd=None):
    """bond_prices(isin, start, end) -> {date: {"KCP", "KDP", "REN"}} (the Bundesbank download of the main script); params: {date: {B0..T2}};
    value_date(date) -> settlement day of a trade of that day; ctd: {isin: "label of the future"} for the bonds that are cheapest to deliver today."""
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
    days = sorted({d for b in bonds for d in arch.get(b["isin"], {}) if d in params})[-KEEP_DAYS:]
    if not days: raise RuntimeError("no day has both bond prices and curve parameters")
    first = days[0]; vds = {d: value_date(d) for d in days}; rows = []; skipped = 0; worst_gap = 0.0
    for b in bonds:
        px = arch.get(b["isin"], {}); res, yld, fit, shape_last = [], [], [], None; last = None
        for d in days:
            p = point(b, px[d], params[d], vds[d]) if d in px and (b["maturity"] - vds[d]).days > MIN_YEARS * 365.25 else None
            if d in px and p is None and (b["maturity"] - vds[d]).days > MIN_YEARS * 365.25: skipped += 1
            res.append(None if p is None else round(p["resid"], 2)); yld.append(None if p is None else round(p["yld"], 4)); fit.append(None if p is None else round(p["fitted"], 4))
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
    with open(raw_dir / ARCHIVE, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["isin", "date", "clean", "dirty", "yield"])
        for b in bonds:
            for d in sorted(arch.get(b["isin"], {})):
                v = arch[b["isin"]][d]; w.writerow([b["isin"], d, v["KCP"], v["KDP"], v["REN"]])
    log(f"German bonds against the curve on {asof}: {len(live)} bonds of {len(bonds)} listed, {len(days)} days since {first}; residual {mean:+.2f} bp on average, {rms:.2f} bp root mean square; "
        f"yield computed from the dirty price within {worst_gap:.3f} bp of the published one; {skipped} bond-days left out (no first-coupon shape gives the published yield)")
    note = ("Each German bond against the curve the Bundesbank estimates the same day. Fitted yield: the cash flows of the bond are discounted at the zero-coupon rates of the curve "
            "(six published parameters, rates compounded once a year) and the yield of that price is taken. Rich / cheap = published yield minus fitted yield, in bp: "
            "positive, the bond yields more than the curve says (cheap); negative, less (rich). Prices, yields and curve are Bundesbank figures of one time of day, around midday. "
            "A curve of six parameters cannot pass through every bond: a residual of 2 or 3 bp is the usual size, and bonds that are cheapest to deliver into a future, "
            "green bonds and very low coupons stand away from it for known reasons. The z-score reads the residual of today against its own history, which is what a relative value screen looks at. "
            "A new bond pays a long first coupon: its first period is read from the published accrued interest, and a day on which the yield computed here is not the published yield is left out.")
    return dict(asof=asof, sources=["bbk_prices", "bbk_curve"], note=note, dates=days, first=first, tolerance_bp=YIELD_TOL,
                stats=dict(bonds=len(live), mean_bp=round(mean, 2), rms_bp=round(rms, 2), skipped=skipped, worst_yield_gap_bp=round(worst_gap, 4)), bonds=rows)


def write(obj, path):
    """indent=1, the two history arrays of each bond on one line each."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@array-{len(held) - 1}@@"
    txt = json.dumps(dict(obj, dates=hold(obj["dates"]), bonds=[dict(b, resid_hist=hold(b["resid_hist"]), yld_hist=hold(b["yld_hist"])) for b in obj["bonds"]]), indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)
