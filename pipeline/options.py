"""Eurex options on bond futures: daily settlement prices by strike, and the implied volatilities computed from them.

Writes data/options.json and keeps data/raw/eurex_options.csv, an archive of the strikes around the money, because Eurex serves about 40 trading days only.
The endpoint is the one the Eurex product pages call: /api/v1/overallstatistics/<product>?filtertype=detail&productdate=<expiry>&busdate=<day>&contracttype=M

Method. The premium of these options is paid futures-style (daily margin, like the future itself), so nothing is discounted and early exercise is never worth it:
a price is Black's formula on the futures price with a zero rate, and call - put = future - strike on every strike.
- forward: the median over the strikes of strike + call - put (the settlement price of the underlying future, read from the options themselves);
- volatility of a strike: the one that gives back the settlement price of its out-of-the-money option (put below the forward, call at or above it), time counted in
  calendar days / 365. It is left out when half a tick of rounding in that price moves it by more than 3 % of its level;
- at the money: linear in strike between the two strikes around the forward;
- 25 delta: linear in delta between the two neighbouring strikes around a call delta of 0.25 (call) and of 0.75 (put). Risk reversal = call minus put;
- yield volatility, in basis points a year: volatility x forward / dv01, dv01 being the change of the futures price for one basis point of the forward yield
  of the deliverable bond with the lowest forward yield (pipeline/update.py). One bond, no switch option: an approximation. A day is a year / sqrt(252);
- straddle: twice the Black price of the call struck at the forward, at the at-the-money volatility; in basis points it is divided by the same dv01.
"""
import csv, datetime as dt, json, math, statistics, time

API = "https://www.eurex.com/api/v1/overallstatistics/"
# code, Eurex product number, name, underlying future, country, minimum price change
OPTIONS = [("OGBS", 70040, "Options on Euro-Schatz futures", "FGBS", "DE", 0.005), ("OGBM", 70042, "Options on Euro-Bobl futures", "FGBM", "DE", 0.005),
           ("OGBL", 70050, "Options on Euro-Bund futures", "FGBL", "DE", 0.01), ("OGBX", 2266776, "Options on Euro-Buxl futures", "FGBX", "DE", 0.02),
           ("OOAT", 70058, "Options on Euro-OAT futures", "FOAT", "FR", 0.01), ("OBTP", 70060, "Options on Long-Term Euro-BTP futures", "FBTP", "IT", 0.01)]
COLS = ["busdate", "product", "expiry", "forward", "strike", "call", "put", "call_oi", "put_oi"]
FULL = 3          # monthly expiries published in full for the latest day, and archived
SIDE = 12         # most strikes archived on each side of the forward
MIN_DAYS = 5      # an expiry closer than this is not archived: its volatilities are too sensitive to one tick
REL = 0.03        # a volatility is shown when half a tick of rounding moves it by less than this share of its level
LINES = 6         # expiries kept in the history of a product
_N = statistics.NormalDist()


def iso(x): return f"{x[:4]}-{x[4:6]}-{x[6:]}"


def under(expiry):
    """Contract month (yyyymm) of the future an option delivers into. The option month is the month after its last trading day;
    its future is the next quarterly month (the same month for a March, June, September or December option)."""
    y, m = int(expiry[:4]), int(expiry[5:7]) + 1
    if m > 12: y, m = y + 1, 1
    q = next(x for x in (3, 6, 9, 12) if x >= m)
    return f"{y}{q:02d}"


def month_label(expiry):
    y, m = int(expiry[:4]), int(expiry[5:7]) + 1
    if m > 12: y, m = y + 1, 1
    return dt.date(y, m, 1).strftime("%b %y")


def black(F, K, T, s, call):
    """Price of an option on a future with futures-style premium: Black's formula without discounting."""
    sd = s * math.sqrt(T); d1 = math.log(F / K) / sd + sd / 2
    return F * _N.cdf(d1) - K * _N.cdf(d1 - sd) if call else K * _N.cdf(sd - d1) - F * _N.cdf(-d1)


def implied(F, K, T, price, call):
    """Volatility that gives back the price, by bisection. None when no volatility does (no time value, or a price above the model's range)."""
    if T <= 0 or price <= max(F - K if call else K - F, 0) + 1e-12: return None
    lo, hi = 1e-6, 5.0
    if black(F, K, T, hi, call) <= price: return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if black(F, K, T, mid, call) < price: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def call_delta(F, K, T, s): sd = s * math.sqrt(T); return _N.cdf(math.log(F / K) / sd + sd / 2)


def forward(rows):
    """Futures price implied by put-call parity: the median over the strikes of strike + call - put."""
    return round(statistics.median(k + v[0] - v[1] for k, v in rows.items()), 4) if rows else None


def smile(rows, F, tick, days):
    """Volatility (a fraction, None when left out) and call delta of every strike. rows = {strike: (call, put, ...)}."""
    T = days / 365; out = {}
    for k in sorted(rows):
        call = k >= F; price = rows[k][0 if call else 1]; v = implied(F, k, T, price, call)
        if v is not None:
            lo, hi = implied(F, k, T, price - tick / 2, call), implied(F, k, T, price + tick / 2, call)
            if lo is None or hi is None or (hi - lo) / 2 > REL * v: v = None
        out[k] = (v, call_delta(F, k, T, v) if v is not None else None)
    return out


def summary(rows, F, tick, days, dv01=None):
    """At-the-money volatility, 25-delta volatilities and the at-the-money straddle of one expiry on one day.
    Returns (figures, smile, strikes the figures rest on); a figure that cannot be computed is None."""
    sm = smile(rows, F, tick, days); ks = [k for k in sorted(sm) if sm[k][0] is not None]; used = set(); T = days / 365
    atm = None
    lo = [k for k in ks if k <= F]; hi = [k for k in ks if k >= F]
    if lo and hi:
        a, b = lo[-1], hi[0]; used |= {a, b}
        atm = sm[a][0] if a == b else sm[a][0] + (sm[b][0] - sm[a][0]) * (F - a) / (b - a)

    def at_delta(target):
        for a, b in zip(ks, ks[1:]):            # call delta falls as the strike rises
            da, db = sm[a][1], sm[b][1]
            if da >= target >= db and da > db:
                used.update((a, b)); return sm[a][0] + (sm[b][0] - sm[a][0]) * (da - target) / (da - db)
        return None
    c25, p25 = at_delta(0.25), at_delta(0.75)
    pct = lambda v, d=3: None if v is None else round(v * 100, d)
    out = dict(forward=F, atm=pct(atm), c25=pct(c25), p25=pct(p25),
               rr25=pct(c25 - p25) if c25 is not None and p25 is not None else None,
               bf25=pct((c25 + p25) / 2 - atm) if None not in (c25, p25, atm) else None, straddle=None, dv01=dv01, atm_bp=None, atm_bpd=None, straddle_bp=None)
    if atm is not None:
        st = 2 * black(F, F, T, atm, True); out["straddle"] = round(st, 4)
        if dv01: out["atm_bp"] = round(atm * F / dv01, 1); out["atm_bpd"] = round(atm * F / dv01 / math.sqrt(252), 2); out["straddle_bp"] = round(st / dv01, 1)
    return out, sm, used


def archived(rows, F, tick, days):
    """Strikes kept in the archive: those within about one standard deviation of the forward (1.25 x the premium of the straddle nearest the money),
    at most SIDE on each side, and always the strikes the figures of summary() rest on, so that the archive gives the same figures as the full list."""
    ks = sorted(rows); k0 = min(ks, key=lambda k: abs(k - F)); width = 1.25 * (rows[k0][0] + rows[k0][1])
    lo = [k for k in ks if k < F and F - k <= width][-SIDE:]; hi = [k for k in ks if k >= F and k - F <= width][:SIDE]
    return sorted(set(lo + hi) | summary(rows, F, tick, days)[2])


def detail(get, pid, expiry, bus):
    """{strike: (call settle, put settle, call open interest, put open interest, call volume, put volume)} for one expiry on one day."""
    js = json.loads(get(f"{API}{pid}?filtertype=detail&productdate={expiry}&busdate={bus}&contracttype=M"))
    c = {r["strike"]: r for r in js.get("dataRowsCall", [])}; p = {r["strike"]: r for r in js.get("dataRowsPut", [])}
    return {k: (c[k]["dSettle"], p[k]["dSettle"], int(c[k].get("openInterest") or 0), int(p[k].get("openInterest") or 0), int(c[k].get("volume") or 0), int(p[k].get("volume") or 0))
            for k in sorted(set(c) & set(p)) if (c[k].get("dSettle") or 0) > 0 and (p[k].get("dSettle") or 0) > 0}


def monthlies(get, pid, bus, sleep):
    js = json.loads(get(f"{API}{pid}?busdate={bus}&filtertype=overview")); time.sleep(sleep)
    return [r for r in js.get("dataRows", []) if r.get("contractType") == "M"]


def write(obj, path):
    """One product per line: the file stays small and a change of one product is one line in a diff."""
    head = {k: v for k, v in obj.items() if k != "products"}
    txt = json.dumps(head, separators=(",", ":"))[:-1] + ',"products":[\n' + ",\n".join(json.dumps(p, separators=(",", ":")) for p in obj["products"]) + "\n]}\n"
    path.write_text(txt)


def trading_days(get, today):
    """Trading days Eurex serves at the moment, oldest first. The answer of any recent day carries the list."""
    err = None
    for back in range(5):
        d = today - dt.timedelta(days=back)
        for q in ("&filtertype=overview", ""):
            try:
                head = json.loads(get(f"{API}70050?busdate={d:%Y%m%d}{q}", tries=3 if not back and q else 1))
                days = sorted(dt.datetime.strptime(x[:10], "%d-%m-%Y").date() for x in head["header"]["tradingDates"])
                if days: return days
            except Exception as e: err = e
    raise RuntimeError(f"no list of trading days ({err})")


def build(get, log, raw_dir, prev=None, dv01=None, per_run=14, sleep=0.25, today=None):
    """Returns the dict for data/options.json, or the previous one when Eurex does not answer.
    dv01(future code, contract month yyyymm, date) gives the price value of a basis point of that future on that date, or None."""
    path = raw_dir / "eurex_options.csv"; seen_path = raw_dir / "eurex_options_days.csv"; arch = {}; seen = set()
    if path.exists():
        for r in csv.DictReader(open(path)): arch[(r["busdate"], r["product"], r["expiry"], float(r["strike"]))] = r
    if seen_path.exists(): seen = {(r["busdate"], r["product"]) for r in csv.DictReader(open(seen_path))}
    try: days = trading_days(get, today or dt.date.today())
    except Exception as e:
        log(f"Eurex options: FAILED ({e}); previous file kept"); return prev
    fetched = 0
    prev_by = {p["code"]: p for p in (prev or {}).get("products", [])}
    dv = (lambda fut, e, d: dv01(fut, under(e), d)) if dv01 else (lambda *a: None)

    def keep(day, code, expiry, rows, tick):
        """Replace the archived strikes of one expiry on one day."""
        for k in [k for k in arch if k[:3] == (day, code, expiry)]: del arch[k]
        n = (dt.date.fromisoformat(expiry) - dt.date.fromisoformat(day)).days
        if n < MIN_DAYS: return
        F = forward(rows)
        for k in archived(rows, F, tick, n):
            c, p, coi, poi, *_ = rows[k]
            arch[(day, code, expiry, k)] = dict(busdate=day, product=code, expiry=expiry, forward=f"{F:g}", strike=f"{k:g}", call=f"{c:g}", put=f"{p:g}", call_oi=str(coi), put_oi=str(poi))

    def one_day(last):
        """The products of one settlement day, read in full. A product Eurex does not answer for is absent."""
        nonlocal fetched
        bus = last.strftime("%Y%m%d"); out = []
        for code, pid, name, fut, country, tick in OPTIONS:
            try:
                exps = []
                for r in [r for r in monthlies(get, pid, bus, sleep) if r["date"] > bus][:FULL]:
                    d = detail(get, pid, r["date"], bus); time.sleep(sleep); fetched += 1
                    if len(d) < 3: continue
                    e = iso(r["date"]); n = (dt.date.fromisoformat(e) - last).days; F = forward(d); ks = sorted(d)
                    fig, sm, _ = summary(d, F, tick, n, dv(fut, e, last.isoformat()))
                    exps.append(dict(expiry=e, days=n, month=month_label(e), under=under(e), **fig,
                                     volume=int(r.get("total") or 0), call_open_interest=int(r.get("callOpenInterest") or 0), put_open_interest=int(r.get("putOpenInterest") or 0),
                                     strikes=ks, call=[d[k][0] for k in ks], put=[d[k][1] for k in ks],
                                     vol=[None if sm[k][0] is None else round(sm[k][0] * 100, 3) for k in ks], delta=[None if sm[k][1] is None else round(sm[k][1], 3) for k in ks],
                                     call_oi=[d[k][2] for k in ks], put_oi=[d[k][3] for k in ks], call_volume=[d[k][4] for k in ks], put_volume=[d[k][5] for k in ks]))
                    keep(last.isoformat(), code, e, d, tick)
                if not exps: raise RuntimeError("no monthly expiry with settlement prices")
                out.append(dict(code=code, name=name, future=fut, country=country, tick=tick, asof=last.isoformat(), expiries=exps)); seen.add((last.isoformat(), code))
            except Exception as e: log(f"  options {code} on {last}: {e}")
        return out

    # the latest day Eurex has prices for: today's list can run ahead of the option prices by a few hours
    fresh, last = [], days[-1]
    for cand in reversed(days[-3:]):
        fresh = one_day(cand)
        if fresh: last = cand; break
    got = {p["code"]: p for p in fresh}
    products = [got[c[0]] if c[0] in got else {k: v for k, v in prev_by[c[0]].items() if k != "history"} for c in OPTIONS if c[0] in got or c[0] in prev_by]
    if len(fresh) < len(OPTIONS): log(f"  options: {len(fresh)} of {len(OPTIONS)} products read for {last}; the others keep their previous figures")
    # archive of earlier days, a few per run, newest first. A day read once is not read again, whatever it held.
    tick_of = {c[0]: c[5] for c in OPTIONS}
    todo = [d for d in reversed(days) if d < last and any((d.isoformat(), c[0]) not in seen for c in OPTIONS)][:per_run]
    for d in todo:
        b = d.strftime("%Y%m%d")
        for code, pid, *_ in OPTIONS:
            if (d.isoformat(), code) in seen: continue
            try:
                for r in [r for r in monthlies(get, pid, b, sleep) if r["date"] > b][:FULL]:
                    if (dt.date.fromisoformat(iso(r["date"])) - d).days < MIN_DAYS: continue
                    det = detail(get, pid, r["date"], b); time.sleep(sleep); fetched += 1
                    if len(det) >= 3: keep(d.isoformat(), code, iso(r["date"]), det, tick_of[code])
                seen.add((d.isoformat(), code))
            except Exception as e: log(f"  options archive {code} {d}: {e}")
    with open(seen_path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["busdate", "product"]); w.writerows(sorted(seen))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, COLS); w.writeheader(); [w.writerow(arch[k]) for k in sorted(arch)]
    # history by product and expiry, recomputed from the archive with the function used for the latest day
    for p in products:
        by = {}
        for (day, code, expiry, k), r in arch.items():
            if code == p["code"]: by.setdefault((expiry, day), {})[k] = (float(r["call"]), float(r["put"]), float(r["forward"]))
        hist = {}
        for (expiry, day), rows in sorted(by.items()):
            F = next(iter(rows.values()))[2]; n = (dt.date.fromisoformat(expiry) - dt.date.fromisoformat(day)).days
            fig = summary(rows, F, p["tick"], n, dv(p["future"], expiry, day))[0]
            if fig["atm"] is None: continue
            H = hist.setdefault(expiry, dict(expiry=expiry, month=month_label(expiry), under=under(expiry), dates=[], forward=[], atm=[], rr25=[], atm_bp=[]))
            H["dates"].append(day); [H[x].append(fig[x]) for x in ("forward", "atm", "rr25", "atm_bp")]
        p["history"] = [hist[e] for e in sorted(hist)][-LINES:]
    left = sum(1 for d in days if d < last and any((d.isoformat(), c[0]) not in seen for c in OPTIONS))
    log(f"Eurex options on {last}: {len(products)} products, {fetched} expiries read, archive {len(arch)} rows over {len({k[0] for k in arch})} days, {left} earlier days still to archive")
    for p in products:
        log(f"  {p['code']} ({p['asof']}): " + "; ".join(f"{e['month']} exp {e['expiry']} on {e['under']} fwd {e['forward']} ATM {e['atm']} %"
                                                      + (f" = {e['atm_bp']} bp/y" if e["atm_bp"] is not None else "") for e in p["expiries"]))
    note = ("Daily settlement prices by strike: Eurex, shown with the written consent of Deutsche Boerse. Monthly expiries only, the first three. "
            "The premium of these options is paid futures-style, so a price is Black's formula on the futures price without discounting, and call minus put equals future minus strike: "
            "the forward of each expiry is read from the options themselves and equals the settlement price of its future. "
            "The volatility of a strike is taken from its out-of-the-money option, with time in calendar days over 365; it is left out when half a tick of rounding in the settlement price "
            "moves it by more than 3 % of its level, which removes the far strikes. At the money is interpolated in strike, 25 delta in delta; the risk reversal is call minus put. "
            "Yield volatility converts the volatility of the futures price with the price value of a basis point of the deliverable bond that has the lowest forward yield: "
            "one bond and no switch option, so it is an approximation. Eurex sets these settlement prices with a binomial model, so a strike that did not trade still has a price.")
    return dict(asof=max(p["asof"] for p in products) if products else last.isoformat(), sources=["eurex_options"], note=note, products=products)
