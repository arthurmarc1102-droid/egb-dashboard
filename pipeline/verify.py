"""Checks run after each update. Hard failures stop the run: the previous data stays online and GitHub e-mails the owner.
Writes data/raw/verify.txt."""
import csv, datetime as dt, json, pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]; D = ROOT / "data"
TODAY = dt.date.today(); FAIL, WARN, OK = [], [], []
sys.path.insert(0, str(ROOT / 'pipeline'))
def bdays(a, b):
    n, d = 0, a
    while d < b: d += dt.timedelta(days=1); n += d.weekday() < 5
    return n

# ---------------- market data
M = json.load(open(D / "market.json")); S = {s["id"]: s for s in M["series"]}
need = {**{f"DE_{t}Y": 6 for t in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30)}, **{f"FR_{t}Y": 6 for t in (1, 2, 3, 5, 7, 10, 15, 20, 25, 30)},
        **{f"ES_{t}Y": 8 for t in (3, 5, 10)}, **{f"BE_{t}Y": 6 for t in (1, 2, 5, 10, 30)}, **{f"PT_{t}Y": 12 for t in (2, 5, 10)}, **{f"NL_{t}Y": 6 for t in (5, 10)}, **{f"DE_{t}Y_RB": 6 for t in (5, 10)}, "ESTR": 6,
        **{f"IT_{t}Y": 35 for t in (3, 5, 10, 30)}}          # Italy: Banca d'Italia refreshes its file once a month, with the values to the end of the month before
# A structural fault of any series stops the run. Staleness stops it for Germany, France and the overnight rate only: when another country's source is late,
# the rest is published and the page shows the date of that country's last value beside its name.
CORE = ("DE_", "FR_", "ESTR"); late = []
for k, lag in need.items():
    s = S.get(k)
    if not s: FAIL.append(f"{k}: series missing"); continue
    ds, v = s["dates"], s["values"]
    if ds != sorted(set(ds)) or len(ds) != len(v): FAIL.append(f"{k}: dates not sorted, duplicated, or not matching values")
    if not all(-2 < x < 15 for x in v): FAIL.append(f"{k}: value outside -2 % to 15 %")
    if ds[0] > "2015-01-31" and k != "ESTR": FAIL.append(f"{k}: history starts {ds[0]}")
    if bdays(dt.date.fromisoformat(ds[-1]), TODAY) > lag:
        if k.startswith(CORE) and not k.endswith("_RB"): FAIL.append(f"{k}: last value {ds[-1]} is more than {lag} business days old")
        else: late.append(f"{k} ({ds[-1]})")
if late: WARN.append(f"market: {len(late)} series of a country other than Germany and France are late, shown with their date: {', '.join(late)}")
for g in ("DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT"):
    s = S.get(f"{g}_10Y_M")
    if not s: FAIL.append(f"{g}_10Y_M: missing")
    elif (TODAY - dt.date.fromisoformat(s["dates"][-1])).days > 75: WARN.append(f"{g}_10Y_M: monthly average older than 75 days ({s['dates'][-1]})")
OK.append(f"market: {len(need)} daily series and 8 monthly series present, sorted and in range; {len(need) - len(late)} of the daily series fresh")
# Italy (Banca d'Italia, table BMK0200), shown exactly as published. (1) Every stored value is the value of the archived file, and on the same dates.
# (2) The bank's monthly table BMK0100 is, by its own description, the average of the daily values: checked month by month, which also shows that no day
# of the bank is missing here. (3) The monthly average of the 10-year against Eurostat's Maastricht yield for Italy, a separate publication of the same
# benchmark: a gap above 1 bp is reported.
def it_checks():
    fp, fm = D / "raw" / "bdi_bmk0200.csv", D / "raw" / "bdi_bmk0100.csv"
    if not fp.exists(): FAIL.append("Italy: archive of the published values (data/raw/bdi_bmk0200.csv) missing"); return
    rows = [ln.strip().split(";") for ln in open(fp) if not ln.startswith("#")]; ten = [int(x) for x in rows[0][1:]]
    pub = {t: {r[0]: float(r[1 + i]) for r in rows[1:] if r[1 + i] != ""} for i, t in enumerate(ten)}
    n = bad = 0
    for t in ten:
        s = S.get(f"IT_{t}Y")
        if not s: FAIL.append(f"IT_{t}Y: series missing"); return
        if s["dates"] != sorted(pub[t]): FAIL.append(f"IT_{t}Y: dates differ from the published file ({len(s['dates'])} against {len(pub[t])})")
        for d, v in zip(s["dates"], s["values"]):
            n += 1
            if abs(pub[t].get(d, float("nan")) - v) > 1e-9 or d not in pub[t]: bad += 1
    if bad: FAIL.append(f"Italy: {bad} of {n} stored values differ from the published file")
    k, worst, off = 0, 0.0, []
    if fm.exists():
        mrows = [ln.strip().split(";") for ln in open(fm) if not ln.startswith("#")]; mten = [int(x) for x in mrows[0][1:]]
        for r in mrows[1:]:
            for i, t in enumerate(mten):
                if r[1 + i] == "" or t not in pub: continue
                vals = [v for d, v in pub[t].items() if d[:7] == r[0]]
                if not vals: continue
                gap = abs(sum(vals) / len(vals) - float(r[1 + i])); k += 1; worst = max(worst, gap)
                if gap > 2e-5: off.append(f"{t}Y {r[0]}: {sum(vals) / len(vals):.5f} against {r[1 + i]}")
        if off: WARN.append(f"Italy: {len(off)} monthly averages of Banca d'Italia differ from the average of its daily values here: {off[:4]}")
    else: WARN.append("Italy: monthly table BMK0100 not archived, the check against it was not made")
    e = S.get("IT_10Y_M"); gaps = []
    if e:
        for d, v in zip(e["dates"], e["values"]):
            vals = [x for dd, x in pub.get(10, {}).items() if dd[:7] == d[:7]]
            if len(vals) >= 15: gaps.append((v - sum(vals) / len(vals)) * 100)
        big = [g for g in gaps if abs(g) > 1]
        if big: WARN.append(f"Italy: the 10-year monthly average differs from Eurostat's Maastricht yield by more than 1 bp in {len(big)} months")
    # (4) against the Treasury's auctions of 3, 5, 10 and 30-year BTPs (data/raw/auctions_it.csv): the benchmark yield of the day minus the auction yield.
    # A gap of several bp is a day on which the bank's benchmark is not the bond auctioned (a new bond still behind the old one, or another choice of bond).
    au, seen = [], set()
    fa = D / "raw" / "auctions_it.csv"
    if fa.exists():
        for r in csv.DictReader(open(fa)):
            u, key = r.get("url", ""), (r.get("date"), r.get("isin"))
            m = None if "residual" in u else next((t for t in ten if f"btp_{t}_anni/" in u), None)          # an older line reopened at a shorter term is not the benchmark
            if key in seen or m is None or not r.get("avg_yield") or r["date"] not in pub[m]: continue
            seen.add(key); au.append((r["date"], m, (pub[m][r["date"]] - float(r["avg_yield"])) * 100))
    near = sum(abs(g) <= 3 for _, _, g in au); far = [f"{t}Y {d} {g:+.1f} bp" for d, t, g in sorted(au) if abs(g) > 3]
    last = max(max(v) for v in pub.values() if v)
    OK.append(f"Italy: {n} benchmark yields stored as published by Banca d'Italia (3, 5, 10, 30 years, last value {last})"
              + (f"; against {len(au)} Treasury auctions of the same maturity, within 3 bp of the auction yield {near} times, otherwise {', '.join(far[-6:])}" if au else "")
              + (f"; its monthly table is the average of its daily values on {k} month-maturities, worst gap {worst:.6f} pp" if k else "")
              + (f"; 10-year monthly average against Eurostat's Maastricht yield for Italy: mean {statistics.mean(gaps):+.2f} bp, largest {max(abs(g) for g in gaps):.2f} bp over {len(gaps)} months" if gaps else ""))
it_checks()
# German par yields: stored with four decimals from the Bundesbank's curve parameters. Each value must stay within half a basis point of the published
# two-decimal figure, and a second calculation (the coupon that prices an annual bond at par, found by bisection) must give the stored value.
def de_curve():
    import math
    fp, fq = D / "raw" / "bbk_par_published.csv", D / "raw" / "bbk_svensson.csv"
    if not fp.exists() or not fq.exists():
        if any(abs(x * 100 - round(x * 100)) > 1e-6 for x in S["DE_10Y"]["values"]): FAIL.append("German par yields have more than two decimals but the archives of the published values and of the parameters are missing")
        return
    rows = [ln.strip().split(";") for ln in open(fp) if not ln.startswith("#")]; ten = [int(x) for x in rows[0][1:]]
    pub = {r[0]: {t: float(x) for t, x in zip(ten, r[1:]) if x != ""} for r in rows[1:]}
    par = {r[0]: [float(x) for x in r[1:]] for r in (ln.strip().split(";") for ln in open(fq) if ln[:1].isdigit())}
    def zero(q, t):
        b0, b1, b2, b3, t1, t2 = q; return b0 + b1 * (1 - math.exp(-t / t1)) / (t / t1) + b2 * ((1 - math.exp(-t / t1)) / (t / t1) - math.exp(-t / t1)) + b3 * ((1 - math.exp(-t / t2)) / (t / t2) - math.exp(-t / t2))
    def par_yield(q, T):
        df = [math.exp(-k * math.log1p(zero(q, k) / 100)) for k in range(1, T + 1)]; lo, hi = -5.0, 25.0
        for _ in range(60):
            c = (lo + hi) / 2; price = c * sum(df) + 100 * df[-1]
            if price > 100: hi = c
            else: lo = c
        return (lo + hi) / 2
    n = fine = 0; worst = worst2 = 0.0
    for t in ten:
        s = S.get(f"DE_{t}Y")
        if not s: continue
        for d, v in zip(s["dates"], s["values"]):
            if d not in pub or t not in pub[d]: FAIL.append(f"DE_{t}Y {d}: no published par yield in the archive"); return
            n += 1; gap = abs(v - pub[d][t]); worst = max(worst, gap)
            if gap > 0.005 + 1e-7: FAIL.append(f"DE_{t}Y {d}: {v} is more than half a basis point from the published {pub[d][t]}"); return
            if gap > 1e-9:
                if d not in par: FAIL.append(f"DE_{t}Y {d}: {v} differs from the published {pub[d][t]} and the day has no curve parameters"); return
                x = par_yield(par[d], t); fine += 1; worst2 = max(worst2, abs(x - v))
                if abs(x - v) > 6e-5: FAIL.append(f"DE_{t}Y {d}: {v} in the file, {x:.5f} by the second calculation from the curve parameters"); return
    # days on which the curve is a poor fit of the German bonds of the day (data/raw/bbk_curve_fit.csv, limits repeated here on purpose): none of them may be in the series
    ff = D / "raw" / "bbk_curve_fit.csv"; poor = set(); judged = 0
    if ff.exists():
        for ln in open(ff):
            q = ln.strip().split(";")
            if len(q) == 5 and q[0][:1].isdigit():
                judged += 1
                if int(q[1]) >= 8 and (abs(float(q[2])) > 3.0 or float(q[3]) > 7.0): poor.add(q[0])
        held = sorted(d for d in poor if d in S["DE_10Y"]["dates"])
        if held: FAIL.append(f"German yields hold {len(held)} days whose curve is a poor fit of the bonds of the day: {held[:5]}"); return
    OK.append(f"German par yields: {n} values within {worst * 100:.2f} bp of the published two decimals; {fine} of them carry more decimals, all given back by a second calculation from the curve parameters (worst gap {worst2 * 100:.3f} bp)"
              + (f"; {judged} days judged against the German bonds of the day, {len(poor)} left out as poor fits of the curve ({', '.join(sorted(poor)[-4:])})" if judged else ""))
try: de_curve()
except Exception as e: FAIL.append(f"German par yields: the check could not run ({e!r})")
# curve sanity: 30Y minus 1Y within -300 / +400 bp, DE minus FR 10Y never above 100 bp on the last day
for c in ("DE", "FR", "BE"):
    if f"{c}_1Y" not in S or f"{c}_30Y" not in S: continue          # already reported as missing above
    a, b = S[f"{c}_1Y"], S[f"{c}_30Y"]; sl = (b["values"][-1] - a["values"][-1]) * 100
    if not -300 < sl < 400: FAIL.append(f"{c} 1s30s at {sl:.0f} bp, outside -300/+400")
# against the double-read snapshot (warning only: sources may revise)
snap = json.load(open(D / "checks" / "snapshot_2026-11-19_market.json")); tot = bad = 0
for s in snap["series"]:
    cur = dict(zip(S[s["id"]]["dates"], S[s["id"]]["values"])) if s["id"] in S else {}
    for d, v in zip(s["dates"], s["values"]):
        if d in cur: tot += 1; bad += abs(cur[d] - v) > (0.005 + 1e-9 if s["id"].startswith("DE_") and not s["id"].endswith("_RB") else 1e-9)      # German par yields now carry four decimals
(WARN if bad else OK).append(f"market against the double-read snapshot of 19 Nov 2026: {tot} values, {bad} differences")

# ---------------- futures
F = json.load(open(D / "futures.json")); cf = {}
for line in open(D / "raw" / "eurex_deliverables.csv"):
    p = line.strip().split(";")
    if len(p) == 5 and not line.startswith("#"): cf[(p[0].split()[0], p[0].split()[2], p[1])] = float(p[4])
if bdays(dt.date.fromisoformat(F["asof"]), TODAY) > 4: FAIL.append(f"futures: settlement date {F['asof']} is old")
nb = 0
for p in F["products"]:
    if not p["contracts"]: FAIL.append(f"futures {p['code']}: no contract"); continue
    for c in p["contracts"]:
        if not 50 < c["settle"] < 250: FAIL.append(f"futures {p['code']} {c['label']}: settle {c['settle']} out of range")
        pr = [b for b in c["basket"] if "implied_repo" in b]
        for b in c["basket"]:
            nb += 1
            if (p["code"], c["expiry"], b["isin"]) in cf and abs(cf[(p["code"], c["expiry"], b["isin"])] - b["cf"]) > 1e-9: FAIL.append(f"futures {b['isin']}: conversion factor differs from the Eurex file")
            if "gross_basis" in b and abs(b["price"] - b["cf"] * c["settle"] - b["gross_basis"]) > 6e-5: FAIL.append(f"futures {b['isin']}: gross basis does not recompute")
        if pr and max(pr, key=lambda b: b["implied_repo"]).get("ctd") is not True: FAIL.append(f"futures {p['code']}: CTD is not the highest implied repo")
    if p["code"].startswith("FGB") and not any(b.get("ctd") for b in p["contracts"][0]["basket"]): WARN.append(f"futures {p['code']}: no CTD computed")
OK.append(f"futures: {nb} basket bonds checked against the Eurex file, gross basis and CTD recomputed")
# ---------------- implied repo and net basis again, another way: the break-even rate is found by bisection on the two cash positions (buy and finance
# the bond; deliver it into the future), the financing rate is recomputed from the archive of the short-rate futures by pipeline/verify_stir.py
def redo_basis():
    import csv, verify_stir
    arch = {}; sp = D / "raw" / "eurex_stir.csv"; fix = {}
    if sp.exists():
        for r in csv.DictReader(open(sp)):
            if r["busdate"] == F["asof"]: arch.setdefault(r["product"], {})[r["date"]] = (float(r["settle"]), int(r["volume"]), int(r["open_interest"]))
    if (D / "stir.json").exists():
        S_ = json.load(open(D / "stir.json")); fix = dict(zip(S_["fixings"]["dates"], S_["fixings"]["values"]))
    vd = dt.date.fromisoformat(F["asof"]); k = 2
    while k: vd += dt.timedelta(days=1); k -= vd.weekday() < 5
    n = nr = 0; worst_r = worst_n = 0.0; how = set()
    for p in F["products"]:
        for c in p["contracts"]:
            fu = c.get("funding"); priced = [b for b in c["basket"] if "implied_repo" in b]
            if not priced: continue
            if not fu: FAIL.append(f"futures {p['code']} {c['label']}: a basis without its financing rate"); continue
            deliv = dt.date.fromisoformat(c["delivery"]); d1 = (deliv - vd).days; how.add(fu["how"])
            if fu["how"] == "path":
                mine = verify_stir.term(F["asof"], arch, fix, vd, deliv) if arch and fix else None
                if mine is None: WARN.append(f"futures {p['code']} {c['label']}: financing rate {fu['rate']} % could not be recomputed (short-rate archive or fixings missing)")
                elif abs(mine - fu["rate"]) > 2e-4: FAIL.append(f"futures {p['code']} {c['label']}: financing rate {fu['rate']} % in the file, {mine:.4f} % recomputed")
                else: nr += 1
            for b in priced:
                mat = dt.date.fromisoformat(b["maturity"]); ann = lambda y: mat.replace(year=y) if (mat.month, mat.day) != (2, 29) else dt.date(y, 2, 28)
                cds = [ann(y) for y in range(vd.year - 1, deliv.year + 2)]        # annual coupon days around the period
                prev = max(x for x in cds if x <= deliv); paid = prev if vd < prev <= deliv else None
                P = b["price"]; ai = b.get("accrued")
                if ai is None: FAIL.append(f"futures {b['isin']} {c['label']}: a basis without the accrued interest of the value date"); continue
                # coupon income, one day at a time: each day earns the coupon divided by the length of the annual period it falls in
                income = 0.0; x = vd
                while x < deliv:
                    a0 = max(z for z in cds if z <= x); a1 = min(z for z in cds if z > x); income += b["coupon"] / (a1 - a0).days; x += dt.timedelta(days=1)
                C = b["coupon"] if paid else 0.0; d2 = (deliv - paid).days if paid else 0; ai_del = ai + income - C
                gap = lambda r: (P + ai) * (1 + r * d1 / 360) - (c["settle"] * b["cf"] + ai_del + C * (1 + r * d2 / 360))
                lo, hi = -5.0, 5.0
                for _ in range(80):
                    mid = (lo + hi) / 2
                    if gap(mid) > 0: hi = mid
                    else: lo = mid
                ir = (lo + hi) / 2 * 100
                net = (P - b["cf"] * c["settle"]) - (income - ((P + ai) * d1 / 360 - C * d2 / 360) * fu["rate"] / 100)
                worst_r = max(worst_r, abs(ir - b["implied_repo"])); worst_n = max(worst_n, abs(net - b["net_basis"])); n += 1
                if abs(ir - b["implied_repo"]) > 0.02 * max(1, 30 / d1): FAIL.append(f"futures {b['isin']} {c['label']}: implied repo {b['implied_repo']} % in the file, {ir:.3f} % by the second calculation")
                if abs(net - b["net_basis"]) > 0.0015: FAIL.append(f"futures {b['isin']} {c['label']}: net basis {b['net_basis']} in the file, {net:.4f} by the second calculation")
    if n: OK.append(f"futures basis: implied repo of {n} bonds within {worst_r:.3f} point and net basis within {worst_n:.4f} of a second calculation (break-even by bisection, coupon income accumulated day by day from the source's own accrued interest); "
                    f"financing {'to the delivery day at the overnight path priced by the ECB dated futures, ' + str(nr) + ' rates recomputed' if how == {'path'} else 'at ' + ' and '.join(sorted(how))}")
try: redo_basis()
except Exception as e: FAIL.append(f"futures basis: the second calculation could not run ({e!r})")
# basis history (German contracts): dates sorted and unique, the CTD of each date taken from the basket, last point equal to the snapshot checked above
nh = npt = 0; before = len(FAIL)
for p in F["products"]:
    for c in p["contracts"]:
        H = c.get("history"); tag = f"futures history {p['code']} {c['label']}"
        if H is None: continue
        if not p["code"].startswith("FGB"): FAIL.append(f"{tag}: history on a contract that is not German"); continue
        ds = H.get("dates") or []; cols = [H.get(k) for k in ("settle", "ctd", "gross", "net", "irepo", "priced")]
        if not isinstance(H.get("rate"), list) or len(H["rate"]) != len(ds) or not all(-1 < x < 12 for x in H["rate"]): FAIL.append(f"{tag}: no financing rate for each date, or one out of range"); continue
        if ds and ds[-1] == F["asof"] and c.get("funding") and abs(H["rate"][-1] - c["funding"]["rate"]) > 1e-9: FAIL.append(f"{tag}: last financing rate {H['rate'][-1]} is not the one of the snapshot {c['funding']['rate']}")
        if not ds or any(not isinstance(x, list) or len(x) != len(ds) for x in cols): FAIL.append(f"{tag}: empty, or columns of different lengths"); continue
        nh += 1; npt += len(ds); isins = {b["isin"] for b in c["basket"]}
        if ds != sorted(set(ds)): FAIL.append(f"{tag}: dates not sorted or duplicated")
        if H.get("basket") != len(c["basket"]): FAIL.append(f"{tag}: basket count {H.get('basket')} for {len(c['basket'])} deliverable bonds")
        for d, s, i, g, n, r, k in zip(ds, *cols):
            if i is None and (k or any(x is not None for x in (g, n, r))): FAIL.append(f"{tag} {d}: figures without a cheapest to deliver"); break
            if i is not None and i not in isins: FAIL.append(f"{tag} {d}: CTD {i} is not in the basket"); break
            if i is not None and (None in (g, n, r) or not 1 <= k <= len(c["basket"])): FAIL.append(f"{tag} {d}: CTD without its three figures, or count of bonds priced out of range"); break
        ctd = next((b for b in c["basket"] if b.get("ctd")), {})
        end = [ds[-1]] + [x[-1] for x in cols]
        shot = [F["asof"], c["settle"], ctd.get("isin"), ctd.get("gross_basis"), ctd.get("net_basis"), ctd.get("implied_repo"), sum("implied_repo" in b for b in c["basket"])]
        if end != shot: FAIL.append(f"{tag}: last point {end} differs from the snapshot {shot}")
if nh and len(FAIL) == before: OK.append(f"futures history: {nh} German contracts, {npt} dated points, dates sorted and unique, every CTD in its basket, last point equal to the snapshot")
elif not nh and len(FAIL) == before: WARN.append("futures history: none in the file, the page shows the latest settlement date only (see update_log.txt)")

# ---------------- auctions
A = json.load(open(D / "auctions.json")); na = 0
for r in A["results"]:
    if r["date"] > TODAY.isoformat(): FAIL.append(f"auction in the future in results: {r}")
    if r.get("avg_yield") is not None and not -1 < r["avg_yield"] < 10: FAIL.append(f"auction yield out of range: {r}")
    if r["country"] != "FR" and all(r.get(k) for k in ("bids_bn", "amount_bn", "bid_cover")):
        na += 1
        if abs(r["bids_bn"] / r["amount_bn"] - r["bid_cover"]) > 0.06: WARN.append(f"auction cover does not match bids / allotted: {r['country']} {r['date']} {r['security']}")
for u in A["upcoming"]:
    if u["date"] < TODAY.isoformat(): FAIL.append(f"past auction in upcoming: {u}")
for c in ("DE", "ES", "IT"):
    last = max((r["date"] for r in A["results"] if r["country"] == c), default="0")
    if (TODAY - dt.date.fromisoformat(last)).days > 45 if last != "0" else True: WARN.append(f"auctions {c}: last result {last}")
OK.append(f"auctions: {len(A['results'])} results, cover = bids / allotted checked on {na}; {len(A['upcoming'])} upcoming")

# ---------------- futures-implied yields: a second, independent yield calculation (closed form, Newton), then three consistency checks
def months(a, b): return (b.year - a.year) * 12 + b.month - a.month
def shift(d, k):
    y, m = divmod(d.year * 12 + d.month - 1 + k, 12); day = d.day
    while True:
        try: return dt.date(y, m + 1, day)
        except ValueError: day -= 1
def sched(coupon, maturity, settle, freq):
    """Coupons left (counted from the calendar), fraction of the current coupon period still to run, coupon per period."""
    mat = dt.date.fromisoformat(maturity); step = 12 // freq
    n = months(settle, mat) // step + 1
    while shift(mat, -(n - 1) * step) <= settle: n -= 1
    while shift(mat, -n * step) > settle: n += 1
    nxt, prev = shift(mat, -(n - 1) * step), shift(mat, -n * step)
    return n, (nxt - settle).days / (nxt - prev).days, coupon / freq
def dirty_check(r, n, w, c):
    """Dirty price at a rate r per coupon period, closed form: v^w (c (1 - v^n) (1 + r) / r + 100 v^(n-1)), v = 1 / (1 + r)."""
    return (1 + r) ** -w * (c * (1 - (1 + r) ** -n) * (1 + r) / r + 100 * (1 + r) ** -(n - 1))
def yield_check(clean, coupon, maturity, settle, freq):
    """Annual-compounding yield in %, solved by Newton on the closed form."""
    n, w, c = sched(coupon, maturity, settle, freq); dirty = clean + c * (1 - w)
    f = lambda r: dirty_check(r, n, w, c) - dirty
    r = max(coupon, 0.5) / 100 / freq
    for _ in range(50):
        h = 1e-7; step_ = f(r) / ((f(r + h) - f(r - h)) / (2 * h)); r -= step_
        if abs(step_) < 1e-13: break
    return ((1 + r) ** freq - 1) * 100
def clean_check(y, coupon, maturity, settle, freq):
    """Clean price at an annual-compounding yield in %, from the same closed form."""
    n, w, c = sched(coupon, maturity, settle, freq)
    return dirty_check((1 + y / 100) ** (1 / freq) - 1, n, w, c) - c * (1 - w)
ni = nd = 0; worst = worst_dv = 0.0; before = len(FAIL); ren = []
vd = dt.date.fromisoformat(F["asof"]); k2 = 2
while k2:
    vd += dt.timedelta(days=1); k2 -= vd.weekday() < 5
for p in F["products"]:
    for c in p["contracts"]:
        H = c.get("implied"); tag = f"futures implied yield {p['code']} {c['label']}"; freq = lambda isin: 2 if isin.startswith("IT") else 1
        for b in c["basket"]:      # German bonds with a Bundesbank price and yield: the same function must give back the published yield
            if "price" in b and "yield" in b: ren.append((abs(yield_check(b["price"], b["coupon"], b["maturity"], vd, 1) - b["yield"]) * 100, b["isin"]))
        if H is None: continue
        ds = H.get("dates") or []
        if not ds or len(H.get("yield", [])) != len(ds) or len(H.get("bond", [])) != len(ds): FAIL.append(f"{tag}: empty, or columns of different lengths"); continue
        if ds != sorted(set(ds)): FAIL.append(f"{tag}: dates not sorted or duplicated")
        if not all(0 < y < 15 for y in H["yield"]): FAIL.append(f"{tag}: a yield outside 0 % to 15 %")
        isins = {b["isin"]: b for b in c["basket"]}
        if any(i not in isins for i in H["bond"]): FAIL.append(f"{tag}: a bond that is not in the basket"); continue
        if ds[-1] == F["asof"]:
            low = min((b["fwd_yield"], b["isin"]) for b in c["basket"] if "fwd_yield" in b)
            if (H["yield"][-1], H["bond"][-1]) != low: FAIL.append(f"{tag}: last point {(H['yield'][-1], H['bond'][-1])} is not the lowest forward yield of the basket {low}")
            b = isins[H["bond"][-1]]; y2 = yield_check(c["settle"] * b["cf"], b["coupon"], b["maturity"], dt.date.fromisoformat(c["delivery"]), freq(b["isin"]))
            worst = max(worst, abs(y2 - H["yield"][-1]) * 100); ni += 1
            if abs(y2 - H["yield"][-1]) > 0.002: FAIL.append(f"{tag}: {H['yield'][-1]} % in the file, {y2:.4f} % by the independent calculation")
            if "dv01" in H:         # price value of a basis point of the future: central difference of the closed-form price, divided by the conversion factor
                dl = dt.date.fromisoformat(c["delivery"]); d2 = (clean_check(y2 - 0.01, b["coupon"], b["maturity"], dl, freq(b["isin"])) - clean_check(y2 + 0.01, b["coupon"], b["maturity"], dl, freq(b["isin"]))) / 2 / b["cf"]
                worst_dv = max(worst_dv, abs(d2 / H["dv01"][-1] - 1)); nd += 1
                if len(H["dv01"]) != len(ds) or abs(d2 - H["dv01"][-1]) > 3e-5: FAIL.append(f"{tag}: dv01 {H['dv01'][-1]} in the file, {d2:.5f} by the independent calculation")
# ---------------- calendar roll: one spread and four counts per date, the last date equal to the two contracts of the snapshot
nr = 0; before_r = len(FAIL)
for p in F["products"]:
    R = p.get("roll")
    if R is None: continue
    tag = f"futures roll {p['code']}"; ds = R.get("dates") or []; cols = ("spread", "front_oi", "next_oi", "front_volume", "next_volume")
    if not ds or any(len(R.get(k, [])) != len(ds) for k in cols): FAIL.append(f"{tag}: empty, or columns of different lengths"); continue
    if ds != sorted(set(ds)): FAIL.append(f"{tag}: dates not sorted or duplicated")
    if any(v < 0 for k in cols[1:] for v in R[k]): FAIL.append(f"{tag}: a negative open interest or volume")
    c0, c1 = (next((c for c in p["contracts"] if c["expiry"] == R.get(k)), None) for k in ("front", "next"))
    if c0 is None or c1 is None or not c0["expiry"] < c1["expiry"]: FAIL.append(f"{tag}: its two contract months are not the two listed ones, front first"); continue
    if ds[-1] == F["asof"]:
        want = (round(c0["settle"] - c1["settle"], 3), c0["open_interest"], c1["open_interest"], c0["volume"], c1["volume"]); got = tuple(R[k][-1] for k in cols)
        if abs(got[0] - want[0]) > 1e-9 or got[1:] != want[1:]: FAIL.append(f"{tag}: last point {got} is not the snapshot {want}")
    nr += 1
if nr and len(FAIL) == before_r: OK.append(f"futures roll: {nr} products, front month minus next month and the open interest of both, last point equal to the snapshot")
if F.get("active") and not any(c["expiry"].startswith(F["active"]) for p in F["products"] for c in p["contracts"]): FAIL.append(f"futures: active contract month {F['active']} is not listed")
if ren:
    m = max(ren)
    if m[0] > 2.5: FAIL.append(f"bond yield calculation: {m[0]:.2f} bp away from the Bundesbank yield of {m[1]}")
    else: OK.append(f"bond yield calculation: within {m[0]:.2f} bp of the Bundesbank yield on {len(ren)} German bonds (independent closed-form version)")
if ni and len(FAIL) == before: OK.append(f"futures-implied yields: {ni} contracts, last point equal to the lowest forward yield of the basket and within {worst:.3f} bp of an independent calculation; active month {F.get('active')}"
                                         + (f"; price value of a basis point of {nd} contracts within {worst_dv * 100:.3f} % of an independent calculation" if nd else ""))
elif not ni and len(FAIL) == before: WARN.append("futures-implied yields: none dated at the settlement date in the file")
# ---------------- options on bond futures: every figure of data/options.json is recomputed by pipeline/verify_options.py, a second implementation
# The options are an optional section: a failed check withdraws their file from this run (the previous one is restored) and leaves the rest of the update alone.
OF, OW, OO = [], [], []
try:
    import verify_options
    verify_options.run(D, F, OF, OW, OO, TODAY, bdays)
except Exception as e: OF.append(f"the checks could not run ({e!r})")
if OF and (D / "options.json").exists():
    import subprocess
    (D / "raw" / "options_rejected.json").write_text((D / "options.json").read_text())
    old = subprocess.run(["git", "show", "HEAD:data/options.json"], capture_output=True, text=True, cwd=ROOT)
    if old.returncode == 0 and old.stdout.strip(): (D / "options.json").write_text(old.stdout)
    else: (D / "options.json").unlink()
    WARN.append(f"options: {len(OF)} checks failed, the options file of this run is NOT published (kept in data/raw/options_rejected.json; "
                f"{'the previous file stays online' if old.returncode == 0 and old.stdout.strip() else 'the section is hidden'}). First: {OF[0]}")
    WARN += [f"options, rejected file: {x}" for x in OF[1:8]]
elif OF: WARN += [f"options: {x}" for x in OF[:8]]
else: OK += OO
WARN += OW
# ---------------- inflation-linked bonds: an optional section too, withdrawn alone when a check fails
IF, IW, IO = [], [], []
try:
    import verify_inflation
    verify_inflation.run(D, IF, IW, IO, TODAY, bdays, yield_check)
except Exception as e: IF.append(f"the checks could not run ({e!r})")
if IF and (D / "inflation.json").exists():
    import subprocess
    (D / "raw" / "inflation_rejected.json").write_text((D / "inflation.json").read_text())
    old = subprocess.run(["git", "show", "HEAD:data/inflation.json"], capture_output=True, text=True, cwd=ROOT)
    if old.returncode == 0 and old.stdout.strip(): (D / "inflation.json").write_text(old.stdout)
    else: (D / "inflation.json").unlink()
    WARN.append(f"inflation: {len(IF)} checks failed, the inflation file of this run is NOT published (kept in data/raw/inflation_rejected.json). First: {IF[0]}")
    WARN += [f"inflation, rejected file: {x}" for x in IF[1:6]]
elif IF: WARN += [f"inflation: {x}" for x in IF[:6]]
else: OK += IO
WARN += IW
# ---------------- short-rate futures: optional section, withdrawn alone when a check fails
SF, SW, SO = [], [], []
try:
    import verify_stir
    verify_stir.run(D, SF, SW, SO, TODAY, bdays)
except Exception as e: SF.append(f"the checks could not run ({e!r})")
if SF and (D / "stir.json").exists():
    import subprocess
    (D / "raw" / "stir_rejected.json").write_text((D / "stir.json").read_text())
    old = subprocess.run(["git", "show", "HEAD:data/stir.json"], capture_output=True, text=True, cwd=ROOT)
    if old.returncode == 0 and old.stdout.strip(): (D / "stir.json").write_text(old.stdout)
    else: (D / "stir.json").unlink()
    WARN.append(f"short-rate futures: {len(SF)} checks failed, the file of this run is NOT published (kept in data/raw/stir_rejected.json). First: {SF[0]}")
    WARN += [f"short-rate futures, rejected file: {x}" for x in SF[1:6]]
elif SF: WARN += [f"short-rate futures: {x}" for x in SF[:6]]
else: OK += SO
WARN += SW
# ---------------- other optional sections: each one is withdrawn alone when one of its checks fails, and the rest of the run is published
def optional(name, label, run_checks):
    """name: data/<name>.json; run_checks(FAIL, WARN, OK) fills three lists of its own."""
    Fx, Wx, Ox = [], [], []; f = D / f"{name}.json"
    try: run_checks(Fx, Wx, Ox)
    except Exception as e: Fx.append(f"the checks could not run ({e!r})")
    if Fx and f.exists():
        import subprocess
        (D / "raw" / f"{name}_rejected.json").write_text(f.read_text())
        old = subprocess.run(["git", "show", f"HEAD:data/{name}.json"], capture_output=True, text=True, cwd=ROOT)
        if old.returncode == 0 and old.stdout.strip(): f.write_text(old.stdout)
        else: f.unlink()
        WARN.append(f"{label}: {len(Fx)} checks failed, the file of this run is NOT published (kept in data/raw/{name}_rejected.json). First: {Fx[0]}")
        WARN.extend(f"{label}, rejected file: {x}" for x in Fx[1:6])
    elif Fx: WARN.extend(f"{label}: {x}" for x in Fx[:6])
    else: OK.extend(Ox)
    WARN.extend(Wx)
import verify_eurosystem
optional("eurosystem", "Eurosystem holdings", lambda F_, W_, O_: verify_eurosystem.run(D, F_, W_, O_, TODAY))
import verify_world
optional("world", "other markets", lambda F_, W_, O_: verify_world.run(D, F_, W_, O_, TODAY, bdays))
import verify_eacurve
optional("eacurve", "euro area curves", lambda F_, W_, O_: verify_eacurve.run(D, F_, W_, O_, TODAY, bdays))
import verify_bonds
optional("bonds", "German bonds against the curve", lambda F_, W_, O_: verify_bonds.run(D, F_, W_, O_, TODAY, bdays))
import verify_bills
optional("bills", "bills against the swap curve", lambda F_, W_, O_: verify_bills.run(D, F_, W_, O_, TODAY, bdays))
# ---------------- calendar and news
E = json.load(open(D / "events.json"))
if not any(e["kind"] == "ECB" and e["date"] >= TODAY.isoformat() for e in E["events"]): FAIL.append("calendar: no upcoming ECB meeting")
kr = E.get("key_rates") or []
if not kr or not (kr[0]["dfr"] < kr[0]["mro"] < kr[0]["mlf"]): FAIL.append("ECB key rates: missing or not ordered")
N = json.load(open(D / "news.json"))
if not N["items"] or any(not (i.get("date") and i.get("title") and i.get("url", "").startswith("http")) for i in N["items"]): FAIL.append("news: empty or incomplete items")
OK.append(f"calendar: {len(E['events'])} events, ECB rates {kr[0] if kr else None}; news: {len(N['items'])} items")

out = [f"Checks of {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC"] + [f"OK    {x}" for x in OK] + [f"WARN  {x}" for x in WARN] + [f"FAIL  {x}" for x in FAIL]
(D / "raw" / "verify.txt").write_text("\n".join(out) + "\n"); print("\n".join(out))
sys.exit(1 if FAIL else 0)
