"""Second implementation of the figures of data/stir.json, used by pipeline/verify.py. Written again from the description of the method:
third Wednesdays are found by walking the calendar, growth is accumulated in logarithms, the overnight level of a period is solved with
logarithms, discount factors are stored as log values. Inputs: the archive of settlement prices (data/raw/eurex_stir.csv), the fixings
kept in the file, and the government yields of data/market.json."""
import csv, datetime as dt, json, math

def D(x): return dt.date.fromisoformat(x)
def wed3(y, m):
    d = dt.date(y, m, 1); n = 0
    while True:
        if d.weekday() == 2:
            n += 1
            if n == 3: return d
        d += dt.timedelta(days=1)
def shift3(d): y, m = (d.year, d.month + 3) if d.month <= 9 else (d.year + 1, d.month - 9); return wed3(y, m)
def later(d, months):
    """Same day of the month, that many months later; the last day of the month when it is shorter."""
    k = d.year * 12 + d.month - 1 + months; y, m = k // 12, k % 12 + 1
    for day in range(d.day, 27, -1):
        try: return dt.date(y, m, day)
        except ValueError: pass
    return dt.date(y, m, min(d.day, 28))
def term(day, rows, fix, a, b):
    """Rate in % (simple, actual/360) of the overnight path priced on a settlement date, compounded from a to b (b excluded), with logarithms.
    Fixings up to the latest one on or before the settlement date, then the level of each maintenance period of the ECB dated futures, to four decimals.
    None when those futures do not reach b. Used by pipeline/verify.py to redo the financing of the futures basis."""
    T = D(day); known = sorted(d for d in fix if d <= day)
    if not known or not a < b: return None
    last = fix[known[-1]]; mp = sorted((f"{k[:4]}-{k[4:6]}-{k[6:]}", v[0]) for k, v in rows.get("FEMP", {}).items()); fut = []
    for (s, px), (e, _) in zip(mp, mp[1:]):
        n = (D(e) - D(s)).days
        if D(s) > T: fut.append((D(s), D(e), round(360 * (math.exp(math.log(1 + (100 - px) / 100 * n / 360) / n) - 1) * 100, 4)))
    if not fut or b > fut[-1][1]: return None
    total = 0.0; d = a
    while d < b:
        if d <= D(known[-1]):
            x = d
            while x.isoformat() not in fix and x.isoformat() >= known[0]: x -= dt.timedelta(days=1)
            r = fix.get(x.isoformat(), last)
        else:
            r = last
            for s, e, v in fut:
                if s <= d: r = v
        total += math.log1p(r / 36000); d += dt.timedelta(days=1)
    return math.expm1(total) * 36000 / (b - a).days


def one_day(day, rows, fix, sigma, yields):
    """rows = {product: {yyyymmdd: (settle, volume, open interest)}} -> figures of that settlement date."""
    T = D(day); known = sorted(d for d in fix if d <= day); last = fix[known[-1]]
    def fixed(d):
        while d.isoformat() not in fix:
            d -= dt.timedelta(days=1)
            if d.isoformat() < known[0]: return last
        return fix[d.isoformat()]
    mp = sorted((f"{k[:4]}-{k[4:6]}-{k[6:]}", v[0]) for k, v in rows.get("FEMP", {}).items()); lev = []
    for (a, px), (b, _) in zip(mp, mp[1:]):
        n = (D(b) - D(a)).days; R = (100 - px) / 100
        lev.append((a, b, 360 * (math.exp(math.log(1 + R * n / 360) / n) - 1) * 100))
    fut = [x for x in lev if D(x[0]) > T]
    def level(d):
        if d <= D(known[-1]): return fixed(d)
        r = last
        for a, b, v in fut:
            if D(a) <= d: r = v
        return r
    def lg(f, a, b):                      # log of the growth from a to b (b excluded)
        s = 0.0
        while a < b: s += math.log1p(f(a) / 36000); a += dt.timedelta(days=1)
        return s
    steps = []; prev = last
    for a, b, v in fut: steps.append((a, v, (v - prev) * 100, (v - last) * 100)); prev = v
    q = []; f3 = rows.get("FST3", {})
    for k in sorted(f3):
        s = dt.date(int(k[:4]), int(k[4:6]), int(k[6:])); q.append((s, shift3(s), 100 - f3[k][0], f3[k][2]))
    end_known = D(fut[-1][1]) if fut else None
    chk = {s.strftime("%b %y"): (math.expm1(lg(level, s, e)) * 36000 / (e - s).days, R) for s, e, R, oi in q if end_known and oi > 0 and T < e <= end_known}
    quarterly = [x for x in q if x[0].month in (3, 6, 9, 12) and x[1] > T]; front = next((x for x in quarterly if x[0] <= T), None)
    chain = []
    for x in quarterly:
        if not chain and (x[0] > T if front is None else x[0] == front[1]): chain.append(x)
        elif chain and x[0] == chain[-1][1]: chain.append(x)
    s2 = (sigma / 1e4) ** 2 if sigma else 0.0; ois = {}; ldf = None
    if chain:
        t0 = chain[0][0]
        if front:
            t2 = (front[1] - T).days / 365
            L = math.log(1 + (front[2] - s2 * t2 * t2 / 6 * 100) / 100 * (front[1] - front[0]).days / 360) - lg(fixed, front[0], T)
        else: L = lg(level, T, t0)
        nodes = [(T, 0.0), (t0, -L)]
        for s, e, R, oi in chain:
            t1, t2 = (s - T).days / 365, (e - T).days / 365
            L += math.log(1 + (R - s2 * (t1 * t1 + t1 * t2 + t2 * t2) / 6 * 100) / 100 * (e - s).days / 360); nodes.append((e, -L))
        def ldf(d):
            for (a, x), (b, y) in zip(nodes, nodes[1:]):
                if a <= d <= b: return x + (y - x) * (d - a).days / (b - a).days
        for n in (1, 2, 3, 4, 5):
            pay = [T.replace(year=T.year + k, day=min(T.day, 28) if T.month == 2 else T.day) for k in range(1, n + 1)]
            if ldf(pay[-1]) is None: continue
            ann = sum((b - a).days / 360 * math.exp(ldf(b)) for a, b in zip([T] + pay, pay))
            ois[n] = (1 - math.exp(ldf(pay[-1]))) / ann * 100
    spr = {(c, t): (ser[day] - ois[t] * 365 / 360) * 100 for (c, t), ser in yields.items() if t in ois and day in ser}        # swap rate on the bond basis
    money = {}                             # simple rates of one year and less: the path while it is known, the chain beyond
    for m in (1, 3, 6, 9, 12):
        e = later(T, m); n = (e - T).days
        if end_known and e <= end_known: money[m] = math.expm1(lg(level, T, e)) * 36000 / n
        elif ldf and ldf(e) is not None: money[m] = math.expm1(-ldf(e)) * 36000 / n
    return dict(steps=steps, check=chk, ois=ois, spreads=spr, money=money, last=last)

def run(Dp, FAIL, WARN, OK, today, bdays):
    path = Dp / "stir.json"
    if not path.exists(): WARN.append("short-rate futures: no file yet"); return
    S = json.load(open(path)); before = len(FAIL)
    if bdays(D(S["asof"]), today) > 4: WARN.append(f"short-rate futures: settlement date {S['asof']} is old")
    arch = {}
    for r in csv.DictReader(open(Dp / "raw" / "eurex_stir.csv")): arch.setdefault(r["busdate"], {}).setdefault(r["product"], {})[r["date"]] = (float(r["settle"]), int(r["volume"]), int(r["open_interest"]))
    fix = dict(zip(S["fixings"]["dates"], S["fixings"]["values"]))
    M = json.load(open(Dp / "market.json")); yields = {(s["country"], s["tenor"]): dict(zip(s["dates"], s["values"])) for s in M["series"] if s["group"] == "yield" and s.get("tenor") in (1, 2, 3, 4, 5)}
    es = next((s for s in M["series"] if s["id"] == "ESTR"), None)
    if es:                                # the ECB fixings of the file against the Bundesbank copy already on the site
        other = dict(zip(es["dates"], es["values"])); bad = [d for d in fix if d in other and abs(other[d] - fix[d]) > 1e-9]
        if bad: FAIL.append(f"short-rate futures: {len(bad)} fixings of the euro short-term rate differ between the ECB and the Bundesbank copies, first {bad[0]}")
    if S["asof"] not in arch: FAIL.append("short-rate futures: the settlement date of the file is not in the archive"); return
    f = one_day(S["asof"], arch[S["asof"]], fix, S.get("sigma_bp"), yields)
    # strip: rates, windows, Euribor against the overnight rate
    a3 = arch[S["asof"]].get("FST3", {}); eu = {wed3(int(k[:4]), int(k[4:6])): v for k, v in arch[S["asof"]].get("FEU3", {}).items()}
    if len(S["strip"]) != len(a3): FAIL.append(f"short-rate futures: {len(S['strip'])} contracts in the strip, {len(a3)} in the archive")
    for r in S["strip"]:
        k = r["date"].replace("-", ""); s = D(r["date"])
        if k not in a3 or abs(a3[k][0] - r["settle"]) > 1e-9 or abs(100 - a3[k][0] - r["rate"]) > 6e-5: FAIL.append(f"short-rate futures {r['contract']}: settlement or rate differs from the archive"); continue
        if s != wed3(s.year, s.month) or r["start"] != r["date"] or D(r["end"]) != shift3(s): FAIL.append(f"short-rate futures {r['contract']}: window {r['start']} to {r['end']} is not third Wednesday to third Wednesday")
        e = eu.get(s)
        if (e is None) != (r["euribor"] is None) or (e and (abs(100 - e[0] - r["euribor"]["rate"]) > 6e-5 or abs((r["euribor"]["rate"] - r["rate"]) * 100 - r["basis"]) > 0.011)):
            FAIL.append(f"short-rate futures {r['contract']}: Euribor contract or its difference to the overnight contract differs from the archive")
    # ECB decisions priced
    if len(f["steps"]) != len(S["meetings"]): FAIL.append(f"short-rate futures: {len(S['meetings'])} periods in the file, {len(f['steps'])} recomputed")
    else:
        for m, (a, v, st, cum) in zip(S["meetings"], f["steps"]):
            if m["start"] != a or abs(m["level"] - v) > 1.1e-4 or abs(m["step"] - st) > 0.011 or abs(m["cum"] - cum) > 0.011: FAIL.append(f"short-rate futures, period from {a}: level {m['level']} and step {m['step']} in the file, {v:.4f} and {st:.2f} recomputed")
            if m.get("meeting") and not (0 < (D(m["start"]) - D(m["meeting"])).days <= 10): FAIL.append(f"short-rate futures: period from {m['start']} attached to the meeting of {m['meeting']}")
    worst = 0.0
    if {c["contract"] for c in S["check"]} != set(f["check"]): FAIL.append("short-rate futures: the list of three-month contracts used as a check differs")
    else:
        for c in S["check"]:
            pr, R = f["check"][c["contract"]]; worst = max(worst, abs(pr - R) * 100)
            if abs(pr - c["path"]) > 1.1e-4 or abs((pr - R) * 100 - c["diff"]) > 0.011: FAIL.append(f"short-rate futures, check on {c['contract']}: {c['path']} in the file, {pr:.4f} recomputed")
    if S["check"] and worst > 1.5: WARN.append(f"short-rate futures: the ECB dated futures are {worst:.2f} bp away from a three-month contract; the decisions priced are less reliable today")
    # swap curve and swap spreads
    if {o["tenor"] for o in S["ois"]} != set(f["ois"]): FAIL.append("short-rate futures: the maturities of the swap curve differ")
    else:
        for o in S["ois"]:
            if abs(o["rate"] - f["ois"][o["tenor"]]) > 1.1e-4 or not -1 < o["rate"] < 12 or o["convexity"] < -0.001: FAIL.append(f"short-rate futures, {o['tenor']}-year swap: {o['rate']} in the file, {f['ois'][o['tenor']]:.4f} recomputed")
    if {x["months"] for x in S.get("money", [])} != set(f["money"]): FAIL.append(f"short-rate futures: money-market maturities {[x['months'] for x in S.get('money', [])]} in the file, {sorted(f['money'])} recomputed")
    else:
        for x in S.get("money", []):
            if abs(x["rate"] - f["money"][x["months"]]) > 1.1e-4 or not -1 < x["rate"] < 12: FAIL.append(f"short-rate futures, {x['months']}-month rate: {x['rate']} in the file, {f['money'][x['months']]:.4f} recomputed")
    got = {(x["country"], x["tenor"]): x["spread"] for x in S["spreads"]}
    if set(got) != set(f["spreads"]): FAIL.append(f"short-rate futures: swap spreads for {sorted(got)} in the file, {sorted(f['spreads'])} recomputed")
    else:
        for k, v in got.items():
            if abs(v - f["spreads"][k]) > 0.011: FAIL.append(f"short-rate futures, swap spread {k}: {v} in the file, {f['spreads'][k]:.2f} recomputed")
    # history: the swap curve of every archived date again, and the latest point against the figures above
    H = S["history"]; nh = 0
    if H["dates"] != sorted(set(H["dates"])) or any(len(v) != len(H["dates"]) for v in list(H["ois"].values()) + list((H.get("money") or {}).values()) + list(H["meetings"].values()) + list(H["strip"].values()) + list(H["spreads"].values()) + [H["sigma"]]):
        FAIL.append("short-rate futures history: dates not sorted, or columns of different lengths")
    else:
        for i, d in enumerate(H["dates"]):
            if d not in arch: FAIL.append(f"short-rate futures history {d}: not in the archive"); continue
            g = one_day(d, arch[d], fix, H["sigma"][i], yields); nh += 1
            for n in (1, 2, 3, 4, 5):
                a, b = H["ois"][str(n)][i], g["ois"].get(n)
                if (a is None) != (b is None) or (a is not None and abs(a - b) > 1.1e-4): FAIL.append(f"short-rate futures history {d}: {n}-year swap {a} in the file, {b} recomputed"); break
            for m_, col in (H.get("money") or {}).items():
                a, b = col[i], g["money"].get(int(m_))
                if (a is None) != (b is None) or (a is not None and abs(a - b) > 1.1e-4): FAIL.append(f"short-rate futures history {d}: {m_}-month rate {a} in the file, {b} recomputed"); break
        if H["dates"] and H["dates"][-1] == S["asof"]:
            for o in S["ois"]:
                if H["ois"][str(o["tenor"])][-1] != o["rate"]: FAIL.append("short-rate futures history: last point differs from the figures of the day"); break
    if len(FAIL) == before:
        OK.append(f"short-rate futures on {S['asof']}: {len(S['strip'])} three-month contracts, {len(S['meetings'])} ECB periods, {len(S.get('money', []))} money-market rates and {len(S['ois'])} swap rates equal to a second calculation; "
                  f"the ECB dated futures agree with {len(S['check'])} three-month contracts within {worst:.2f} bp; {len(S['spreads'])} swap spreads, {nh} history dates recomputed")
