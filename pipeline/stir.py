"""Short-rate futures on Eurex: the ECB decisions they price, the overnight-rate swap curve they imply, swap spreads.
Writes data/stir.json and keeps data/raw/eurex_stir.csv (Eurex serves about 44 trading days only).

Three products, daily settlement prices, read at the address the Eurex product pages call:
- FEMP (4853044), ECB dated futures: 100 minus the euro short-term rate compounded over one reserve maintenance period, the period
  that starts when an ECB decision takes effect. The contract date is the first day of the period.
- FST3 (3402482), three-month euro short-term rate futures: 100 minus the rate compounded over the three months that start on the
  third Wednesday of the contract month (the contract date).
- FEU3 (40828), three-month Euribor futures: 100 minus the three-month Euribor fixed two days before the third Wednesday of the contract month.

Method.
- A compounded rate R over D days is turned into the overnight level r that gives it: (1 + r/360)^D = 1 + R D/360.
- Decision priced at a meeting = level of the period that starts after it minus the level of the period before, in basis points.
  The first step is measured from the latest fixing of the euro short-term rate.
- Check of the ECB dated futures, which have no open interest, against the three-month futures, which have: the levels are compounded
  over the window of each three-month contract and compared with its settlement price.
- Swap curve: the quarterly three-month contracts are chained into discount factors (1 + R D/360 for each, the part of the front contract
  that is already fixed being divided out), log-linear in between. A futures rate is above the forward rate: the correction s^2 (T1^2 + T1 T2 + T2^2) / 6
  (Ho-Lee, rate averaged over T1 to T2 in years) is subtracted, s being the yield volatility of the Schatz options when it is known.
  Par rate of n years = (1 - DF_n) / sum of yearly accruals x DF, annual payments, actual/360, starting on the settlement date.
- Yield to swap = government par yield minus the swap rate of the same maturity put on the bond basis (x 365/360), on the same date.
"""
import csv, datetime as dt, io, json, math, statistics, time

API = "https://www.eurex.com/api/v1/overallstatistics/"
PRODUCTS = [("FEMP", 4853044, "ECB dated euro short-term rate futures"), ("FST3", 3402482, "Three-month euro short-term rate futures"), ("FEU3", 40828, "Three-month Euribor futures")]
EST = "https://data-api.ecb.europa.eu/service/data/EST/"
COLS = ["busdate", "product", "date", "settle", "volume", "open_interest"]
TENORS = [1, 2, 3, 4, 5]
MONEY = [1, 3, 6, 9, 12]     # months: swap rates below and at one year, quoted as simple rates (actual/360)
BOND_BASIS = 365 / 360       # a swap rate quoted on actual/360, annual, read as a bond yield on actual/actual
QUARTERS = 10          # quarterly contracts shown in the strip


def iso(x): return f"{x[:4]}-{x[4:6]}-{x[6:]}"
def D(x): return dt.date.fromisoformat(x)


def third_wed(y, m):
    d = dt.date(y, m, 1); return d + dt.timedelta(days=(2 - d.weekday()) % 7 + 14)


def plus_months(d, k):
    y, m = divmod(d.year * 12 + d.month - 1 + k, 12); return y, m + 1


def add_months(d, k):
    """The same day k months later, or the last day of that month when it has no such day."""
    y, m = plus_months(d, k); day = d.day
    while True:
        try: return dt.date(y, m, day)
        except ValueError: day -= 1


def window(code, date):
    """First and last-plus-one day of the period a contract refers to. None for the last ECB dated contract, whose end is not known."""
    d = D(date)
    if code == "FST3": return d, third_wed(*plus_months(d, 3))
    if code == "FEU3": s = third_wed(d.year, d.month); return s, third_wed(*plus_months(s, 3))
    return d, None


def level_of(R, days):
    """Overnight level, in %, that compounds to the rate R (in %) over the given number of days."""
    return ((1 + R / 100 * days / 360) ** (1 / days) - 1) * 36000


def growth(path, a, b):
    """Growth factor of one euro from day a to day b (b excluded), compounded daily at a function day -> overnight level in %."""
    g = 1.0; d = a
    while d < b: g *= 1 + path(d) / 36000; d += dt.timedelta(days=1)
    return g


def compound(path, a, b):
    """The same as an annual rate in %, actual/360."""
    return (growth(path, a, b) - 1) * 36000 / (b - a).days


def fetch_day(get, pid, bus):
    js = json.loads(get(f"{API}{pid}?busdate={bus}"))
    rows = {r["date"]: r for r in js.get("dataRows", []) if r.get("contractType") == "M" and r.get("dSettle")}
    return rows, js.get("header", {})


def ecb_est(get):
    """Latest figures of the ECB's euro short-term rate dataset, and the daily fixings since October 2019."""
    out = {}
    for r in csv.DictReader(io.StringIO(get(EST + "B..?lastNObservations=1&format=csvdata"))):
        try: out[r["KEY"].split(".", 2)[2]] = (r["TIME_PERIOD"], float(r["OBS_VALUE"]))
        except ValueError: pass
    fix = {r["TIME_PERIOD"]: float(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(get(EST + "B.EU000A2X2A25.WT?startPeriod=2019-10-01&format=csvdata"))) if r["OBS_VALUE"]}
    return out, fix


def term_rate(day, rows, fix, a, b):
    """Rate in % (simple, actual/360) of the overnight path priced on one settlement date, compounded from day a to day b (b excluded):
    the fixings up to the latest one, then that fixing until the first ECB dated period starts, then the level of each period.
    None when the ECB dated futures of that date do not reach b, or when a is not before b. Same path as day_figures, built apart
    so that the futures basis can be financed to the delivery day at the rate the market prices, not at the fixing of the day."""
    T = D(day); past = sorted(d for d in fix if d <= day)
    if not past or not a < b: return None
    last_fix = fix[past[-1]]
    mp = sorted((iso(k), v[0]) for k, v in rows.get("FEMP", {}).items()); lev = []
    for (s, px), (e, _) in zip(mp, mp[1:]):
        if D(s) > T: lev.append((D(s), D(e), round(level_of(100 - px, (D(e) - D(s)).days), 4)))        # four decimals, as in day_figures
    if not lev or b > lev[-1][1]: return None
    def path(d):
        if d <= D(past[-1]):
            k = d.isoformat()
            while k not in fix:
                d -= dt.timedelta(days=1); k = d.isoformat()
                if k < past[0]: return last_fix
            return fix[k]
        v = last_fix
        for s, e, x in lev:
            if s <= d: v = x
        return v
    return compound(path, a, b)


def day_figures(day, rows, fix, meetings, sigma, yields=None):
    """Every figure of one settlement date. rows = {product: {contract date yyyymmdd: (settle, volume, open interest)}};
    fix = {date: fixing}; meetings = sorted ECB decision dates; sigma = yield volatility in bp a year or None; yields = {(country, tenor): {date: %}}."""
    T = D(day); out = {}
    past = sorted(d for d in fix if d <= day)
    if not past: return None
    last_fix = fix[past[-1]]
    def realised(d):                                   # the fixing in force on a past calendar day
        k = d.isoformat()
        while k not in fix:
            d -= dt.timedelta(days=1); k = d.isoformat()
            if k < past[0]: return last_fix
        return fix[k]
    # ---- ECB dated futures: one overnight level per maintenance period
    mp = sorted((iso(k), v) for k, v in rows.get("FEMP", {}).items())
    periods = []
    for i, (start, (settle, vol, oi)) in enumerate(mp):
        end = mp[i + 1][0] if i + 1 < len(mp) else None
        R = 100 - settle; lv = level_of(R, (D(end) - D(start)).days) if end else None
        periods.append(dict(start=start, end=end, settle=settle, rate=round(R, 4), level=None if lv is None else round(lv, 4), volume=int(vol or 0), open_interest=int(oi or 0)))
    future = [p for p in periods if D(p["start"]) > T and p["level"] is not None]
    steps = []; prev = last_fix
    for p in future:
        meet = max((m for m in meetings if m < p["start"]), default=None)
        steps.append(dict(p, meeting=meet, step=round((p["level"] - prev) * 100, 2), cum=round((p["level"] - last_fix) * 100, 2))); prev = p["level"]
    out["meetings"] = steps
    out["current"] = next((p for p in periods if D(p["start"]) <= T and (p["end"] is None or D(p["end"]) > T)), None)
    known_to = D(future[-1]["end"]) if future else None                 # the overnight path is known up to this day
    def path(d):
        if d <= D(past[-1]): return realised(d)
        lv = last_fix
        for p in future:
            if D(p["start"]) <= d: lv = p["level"]
        return lv
    # ---- three-month futures: strip, Euribor against the overnight rate, check of the path
    f3 = {k: v for k, v in rows.get("FST3", {}).items()}; eu = {}
    for k, v in rows.get("FEU3", {}).items(): eu[window("FEU3", iso(k))[0]] = (k, v)
    strip = []; check = []
    for k in sorted(f3):
        s, e = window("FST3", iso(k)); settle, vol, oi = f3[k]; R = 100 - settle
        row = dict(contract=s.strftime("%b %y"), date=iso(k), start=s.isoformat(), end=e.isoformat(), settle=settle, rate=round(R, 4), volume=int(vol or 0), open_interest=int(oi or 0),
                   quarterly=s.month % 3 == 0, euribor=None, basis=None)
        if s in eu:
            ek, (es, ev, eo) = eu[s]
            row["euribor"] = dict(date=iso(ek), settle=es, rate=round(100 - es, 4), volume=int(ev or 0), open_interest=int(eo or 0)); row["basis"] = round((100 - es - R) * 100, 2)
        strip.append(row)
        if known_to and row["open_interest"] > 0 and e <= known_to and e > T:
            pr = compound(path, s, e); check.append(dict(contract=row["contract"], futures=round(R, 4), path=round(pr, 4), diff=round((pr - R) * 100, 2)))
    out["strip"] = strip; out["check"] = check
    # ---- swap curve from the quarterly chain
    q = [r for r in strip if r["quarterly"] and D(r["end"]) > T]
    front = next((r for r in q if D(r["start"]) <= T), None)          # the contract whose three months have started: part of it is already fixed
    chain = []
    for r in q:
        if not chain and (D(r["start"]) > T if front is None else r["start"] == front["end"]): chain.append(r)
        elif chain and r["start"] == chain[-1]["end"]: chain.append(r)
    ois = []; s2 = (sigma / 1e4) ** 2 if sigma else 0.0; nodes = None
    def df(nd, d):
        for (a, x), (b, y) in zip(nd, nd[1:]):
            if a <= d <= b: return math.exp(math.log(x) + (math.log(y) - math.log(x)) * (d - a).days / (b - a).days)
        return None
    if chain:
        t0 = D(chain[0]["start"]); nodes = [(T, 1.0)]
        if front:           # growth from the settlement date to the end of the front contract = its whole growth / the growth already fixed
            a, b = D(front["start"]), D(front["end"]); t2 = (b - T).days / 365
            g = (1 + (front["rate"] - s2 * t2 * t2 / 6 * 100) / 100 * (b - a).days / 360) / growth(realised, a, T)
            graw = (1 + front["rate"] / 100 * (b - a).days / 360) / growth(realised, a, T)
        else: g = graw = growth(path, T, t0)
        nodes.append((t0, 1 / g)); raw_nodes = [(T, 1.0), (t0, 1 / graw)]
        for r in chain:
            a, b = D(r["start"]), D(r["end"]); t1, t2 = (a - T).days / 365, (b - T).days / 365; days = (b - a).days
            conv = s2 * (t1 * t1 + t1 * t2 + t2 * t2) / 6 * 100            # in % a year
            g *= 1 + (r["rate"] - conv) / 100 * days / 360; graw *= 1 + r["rate"] / 100 * days / 360
            nodes.append((b, 1 / g)); raw_nodes.append((b, 1 / graw))
        firm_to = T
        for r in chain:                                     # the curve is firm as far as every contract of the chain has open interest
            if r["open_interest"] <= 0: break
            firm_to = D(r["end"])
        def par(nd, n):
            pay = [dt.date(T.year + k, T.month, min(T.day, 28) if T.month == 2 else T.day) for k in range(1, n + 1)]
            dfs = [df(nd, p) for p in pay]
            if any(x is None for x in dfs): return None
            ann = sum((b - a).days / 360 * x for a, b, x in zip([T] + pay, pay, dfs))
            return (1 - dfs[-1]) / ann * 100
        for n in TENORS:
            adj, rw = par(nodes, n), par(raw_nodes, n)
            if adj is None: continue
            end = dt.date(T.year + n, T.month, min(T.day, 28) if T.month == 2 else T.day)
            ois.append(dict(tenor=n, rate=round(adj, 4), raw=round(rw, 4), convexity=round((rw - adj) * 100, 2), firm=end <= firm_to))
    out["ois"] = ois
    # ---- swap rates of one year and less, as simple rates (actual/360) from the settlement date: the overnight path compounded day by day as far
    # as the ECB dated futures reach (they place each step on its date), the discount factors of the chain beyond
    money = []
    for m in MONEY:
        end = add_months(T, m); days = (end - T).days; x = df(nodes, end) if nodes else None
        if known_to and end <= known_to: g, how = growth(path, T, end), "path"
        elif x: g, how = 1 / x, "chain"
        else: continue
        money.append(dict(months=m, end=end.isoformat(), days=days, rate=round((g - 1) * 36000 / days, 4), method=how))
    out["money"] = money
    # ---- swap spreads: government par yield minus the swap rate, same maturity, same date
    spreads = []
    for (c, t), ser in sorted((yields or {}).items()):
        o = next((x for x in ois if x["tenor"] == t), None)
        if o and day in ser:          # the swap pays its fixed rate on actual/360, the bond yield is actual/actual: the swap rate is put on the bond basis (x 365/360) before the difference
            sb = o["rate"] * BOND_BASIS; spreads.append(dict(country=c, tenor=t, yld=ser[day], ois=o["rate"], ois_bond=round(sb, 4), spread=round((ser[day] - sb) * 100, 2), firm=o["firm"]))
    out["spreads"] = spreads
    out["fixing"] = dict(date=past[-1], rate=last_fix)
    return out


def fetch(get, log, raw_dir, per_run=44, sleep=0.3, today=None):
    """Downloads what the archive lacks (and the latest day again) and the ECB fixings. Returns dict(arch, by, fix, est, n), or None when
    Eurex or the ECB does not answer. by = {settlement date: {product: {contract date: (settle, volume, open interest)}}}."""
    path = raw_dir / "eurex_stir.csv"; arch = {}
    if path.exists():
        for r in csv.DictReader(open(path)): arch[(r["busdate"], r["product"], r["date"])] = r
    try:
        est, fix = ecb_est(get)
        if len(fix) < 100: raise RuntimeError(f"{len(fix)} fixings")
    except Exception as e:
        log(f"short-rate futures: ECB euro short-term rate FAILED ({e})"); return None
    days = None; err = None; t = today or dt.date.today()
    for back in range(5):
        try:
            _, head = fetch_day(get, PRODUCTS[1][1], (t - dt.timedelta(days=back)).strftime("%Y%m%d"))
            days = sorted(dt.datetime.strptime(x[:10], "%d-%m-%Y").date() for x in head["tradingDates"])
            if days: break
        except Exception as e: err = e
    if not days: log(f"short-rate futures: Eurex FAILED ({err})"); return None
    have = {(k[0], k[1]) for k in arch}; n = 0
    todo = [days[-1]] + [d for d in reversed(days[:-1]) if any((d.isoformat(), c[0]) not in have for c in PRODUCTS)][:per_run]
    for d in todo:
        for code, pid, _ in PRODUCTS:
            if d != days[-1] and (d.isoformat(), code) in have: continue
            try:
                rows, _ = fetch_day(get, pid, d.strftime("%Y%m%d")); time.sleep(sleep); n += 1
                if rows:
                    for k in [k for k in arch if k[0] == d.isoformat() and k[1] == code]: del arch[k]
                    for k, r in rows.items():
                        arch[(d.isoformat(), code, k)] = dict(busdate=d.isoformat(), product=code, date=k, settle=f"{r['dSettle']:.4f}".rstrip("0").rstrip("."), volume=str(int(r.get("volume") or 0)), open_interest=str(int(r.get("openInt") or 0)))
            except Exception as e: log(f"  short-rate futures {code} {d}: {e}")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS); w.writeheader(); [w.writerow(arch[k]) for k in sorted(arch)]
    by = {}
    for (day, code, k), r in arch.items(): by.setdefault(day, {}).setdefault(code, {})[k] = (float(r["settle"]), int(r["volume"]), int(r["open_interest"]))
    return dict(arch=arch, by=by, fix=fix, est=est, n=n)


def build(get, log, raw_dir, meetings, key_rates, yields=None, sigma=None, prev=None, per_run=44, sleep=0.3, today=None, fetched=None):
    """Returns the dict for data/stir.json, or the previous one when Eurex or the ECB does not answer.
    fetched: the result of fetch() when the archive was already brought up to date earlier in the run."""
    got = fetched or fetch(get, log, raw_dir, per_run, sleep, today)
    if not got: log("short-rate futures: previous file kept"); return prev
    arch, by, fix, est, n = got["arch"], got["by"], got["fix"], got["est"], got["n"]
    full = sorted(d for d in by if "FST3" in by[d])
    if not full: log("short-rate futures: no settlement price; previous file kept"); return prev
    asof = full[-1]; sig = sigma(asof) if callable(sigma) else sigma
    fig = day_figures(asof, by[asof], fix, meetings, sig, yields)
    # history: the same function on every archived date (the volatility of the day when there is one, else the latest)
    H = dict(dates=[], sigma=[], ois={str(n): [] for n in TENORS}, money={str(m): [] for m in MONEY}, meetings={}, strip={}, basis={}, spreads={})
    mp_now = [m["start"] for m in fig["meetings"]]; q_now = [r["date"] for r in fig["strip"] if r["quarterly"]][:QUARTERS]
    for d in full:
        s_d = (sigma(d) if callable(sigma) else sigma) or sig
        f = day_figures(d, by[d], fix, meetings, s_d, yields)
        if not f: continue
        H["dates"].append(d); H["sigma"].append(s_d)
        for n_ in TENORS: H["ois"][str(n_)].append(next((x["rate"] for x in f["ois"] if x["tenor"] == n_), None))
        for m_ in MONEY: H["money"][str(m_)].append(next((x["rate"] for x in f["money"] if x["months"] == m_), None))
        lv = {p["start"]: p["level"] for p in f["meetings"]}
        for m in mp_now: H["meetings"].setdefault(m, []).append(lv.get(m))
        st = {r["date"]: r for r in f["strip"]}
        for k in q_now: H["strip"].setdefault(k, []).append(st[k]["rate"] if k in st else None); H["basis"].setdefault(k, []).append(st[k]["basis"] if k in st else None)
        sp = {(x["country"], x["tenor"]): x["spread"] for x in f["spreads"]}
        for x in fig["spreads"]: H["spreads"].setdefault(f"{x['country']}_{x['tenor']}", []).append(sp.get((x["country"], x["tenor"])))
    kr = key_rates[0] if key_rates else {}
    estr = dict(date=fig["fixing"]["date"], rate=fig["fixing"]["rate"], dfr=kr.get("dfr"), mro=kr.get("mro"), mlf=kr.get("mlf"), rates_since=kr.get("date"),
                averages={k: est.get(f"EU000A2QQF{c}.CR", (None, None))[1] for k, c in (("1W", "16"), ("1M", "24"), ("3M", "32"), ("6M", "40"), ("12M", "57"))},
                averages_date=est.get("EU000A2QQF16.CR", (None, None))[0], index=est.get("EU000A2QQF08.CI", (None, None))[1],
                volume=est.get("EU000A2X2A25.TT", (None, None))[1], banks=est.get("EU000A2X2A25.NB", (None, None))[1], transactions=est.get("EU000A2X2A25.NT", (None, None))[1],
                p25=est.get("EU000A2X2A25.R25", (None, None))[1], p75=est.get("EU000A2X2A25.R75", (None, None))[1], stats_date=est.get("EU000A2X2A25.TT", (None, None))[0])
    worst = max((abs(c["diff"]) for c in fig["check"]), default=None)
    log(f"short-rate futures on {asof}: {n} files read, archive {len(arch)} rows over {len(by)} days; euro short-term rate {estr['rate']} % on {estr['date']}; "
        + "; ".join(f"{m['meeting']} -> {m['start']}: {m['level']:.3f} % ({m['step']:+.1f} bp)" for m in fig["meetings"][:6])
        + f"; path against {len(fig['check'])} three-month contracts: within {worst} bp; swaps " + ", ".join(f"{o['tenor']}Y {o['rate']:.3f}" for o in fig["ois"]) + f"; volatility used {sig} bp")
    note = ("Settlement prices of Eurex short-rate futures, shown with the written consent of Deutsche Boerse. ECB decisions priced: the ECB dated futures settle on the euro short-term rate compounded over one reserve "
            "maintenance period, so each contract gives the overnight level priced for the period that starts when a decision takes effect; a step is the difference between two periods. "
            "These contracts have no open interest: their prices are the exchange's own daily valuation, not traded prices. They are checked every day against the three-month futures, which do trade, "
            "by compounding the levels over each three-month window. Swap curve: the quarterly three-month contracts are chained into discount factors and par rates of annual swaps against the overnight rate, "
            "after a convexity correction (Ho-Lee) with the yield volatility of the Schatz options. Beyond the last contract with open interest the curve rests on exchange valuations and is flagged. "
            "Yield to swap: government par yield minus the swap rate of the same maturity put on the bond basis (the swap pays on actual/360, so its rate is multiplied by 365/360); positive when the bond yields more than the swap, the opposite sign of the swap spread a swap desk quotes. The yields are midday fixings and the futures settle at 17:15, so the difference mixes two times of the day. "
            "Euribor futures give the three-month Euribor priced for each quarter; the Euribor fixings themselves are not shown (licence).")
    recent = [d for d in sorted(fix) if d >= (D(full[0]) - dt.timedelta(days=200)).isoformat() and d <= asof]      # the fixings the figures rest on
    return dict(asof=asof, sources=["eurex_stir", "ecb_estr"], note=note, sigma_bp=sig, estr=estr, check_max=worst, **{k: fig[k] for k in ("current", "meetings", "strip", "check", "ois", "money", "spreads")},
                history=H, fixings=dict(dates=recent, values=[fix[d] for d in recent]))


def write(obj, path):
    path.write_text(json.dumps(obj, separators=(",", ":")) + "\n")
