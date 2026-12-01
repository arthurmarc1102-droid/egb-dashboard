"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 11 of 1 Dec 2026: the fit of the Bundesbank curve on German bonds for the days before 1 June 2022 (round 9 again: its requests asked for the
dirty price too, and the interface answers a series without observations for it before June 2022, which the reader took for a failure).
Round 8 measured every day since 1 June 2022, the first day the Bundesbank publishes a dirty price by bond. Before that date only the clean price and
the yield exist: the regular coupon schedule is tried alone, with its own accrued interest, and a bond-day is kept when the yield computed here is the
published one within 0.3 bp (pipeline/bonds.py, point). Bonds in their first coupon period are therefore left out on those days.
The days of round 8 are kept as they are; this run adds the earlier ones to probe/raw/bbk_curve_fit.csv."""
import csv, datetime as dt, json, math, pathlib, re, statistics, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "pipeline"))
import bonds as B, update as U

out = [f"# Download test, round 11, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", "", "## Fit of the Bundesbank curve on German bonds, days before 1 June 2022 (clean price and yield only)", ""]
CUT = "2022-06-01"; kept = B.read_fit(raw / "bbk_curve_fit.csv")
t0 = time.time()
params = {r[0]: dict(zip(B.SV, map(float, r[1:]))) for r in (ln.strip().split(";") for ln in open(ROOT / "data" / "raw" / "bbk_svensson.csv") if ln[:1].isdigit())}
terms = {}
for r in csv.DictReader(open(ROOT / "data" / "raw" / "auctions_de.csv")):
    m = re.match(r"(\w+) ([\d.]+)% (\d{1,2} \w{3} \d{4})$", r.get("security", "").strip())
    if m and m.group(1) in B.KINDS and r.get("isin"): terms[r["isin"]] = dict(isin=r["isin"], coupon=float(m.group(2)), maturity=dt.datetime.strptime(m.group(3), "%d %b %Y").date())
for line in open(ROOT / "data" / "raw" / "eurex_deliverables.csv"):
    p = line.strip().split(";")
    if len(p) == 5 and not line.startswith("#") and p[1].startswith("DE") and p[1] not in terms:
        try: terms[p[1]] = dict(isin=p[1], coupon=float(p[2]), maturity=dt.datetime.strptime(p[3], "%d.%m.%Y").date())
        except ValueError: pass
out.append(f"- {len(terms)} German bonds in the auction archive and the Eurex baskets, {len(params)} days of curve parameters from {min(params)} to {max(params)}")
by_day = {}; failed = []; npts = skipped = 0; today = dt.date.today().isoformat(); vd_of = {}
for i, b in enumerate(sorted(terms.values(), key=lambda b: b["maturity"])):
    try:
        js = json.loads(U.get(f"{U.BBK}/BBSSY/D.KCP+REN.EUR..{b['isin']}.?format=sdmx_json&lang=en&startPeriod=2015-01-01&endPeriod=2022-05-31"))
        S = js["data"]["structure"]["dimensions"]["series"]; O = js["data"]["structure"]["dimensions"]["observation"][0]["values"]; px = {}
        for key, s in js["data"]["dataSets"][0]["series"].items():
            meas = next(x for x in (S[i]["values"][int(k)]["id"] for i, k in enumerate(key.split(":"))) if x in ("KCP", "REN"))
            for i, v in (s.get("observations") or {}).items():
                if v and v[0] is not None: px.setdefault(O[int(i)]["id"], {})[meas] = float(v[0])
    except Exception as e: failed.append(f"{b['isin']} ({e!r})"[:80]); continue
    for d, v in px.items():
        if d not in params or d >= CUT or not all(k in v for k in ("KCP", "REN")): continue
        v = {k: v[k] for k in ("KCP", "REN")}          # the dirty price is not used here, even on the few days that have one
        vd = vd_of.get(d) or vd_of.setdefault(d, U.value_date(d))
        if (b["maturity"] - vd).days <= B.MIN_YEARS * 365.25: continue
        p = B.point(b, v, params[d], vd)
        if p is None: skipped += 1; continue
        by_day.setdefault(d, []).append(p["resid"]); npts += 1
    time.sleep(0.2)
out.append(f"- {npts} bond-days computed in {time.time() - t0:.0f} s; {skipped} left out (no first-coupon shape gives the published yield); downloads failed: {len(failed)} {failed[:5]}")
rows = []
for d in sorted(by_day):
    v = by_day[d]
    if len(v) >= 5: rows.append((d, len(v), statistics.mean(v), math.sqrt(sum(x * x for x in v) / len(v)), statistics.median(abs(x) for x in v)))
allfit = dict(kept); allfit.update({d: (n, mu, rms, med) for d, n, mu, rms, med in rows})
B.write_fit(raw / "bbk_curve_fit.csv", allfit)
out.append(f"- {len(kept)} days kept from round 8, {len(rows)} earlier days added: {len(allfit)} days in the file")
if rows:
    q = lambda xs, p: sorted(xs)[min(len(xs) - 1, int(p * len(xs)))]
    rm = [r[3] for r in rows]; am = [abs(r[2]) for r in rows]; nb = [r[1] for r in rows]
    out.append(f"- {len(rows)} days with at least 5 bonds, from {rows[0][0]} to {rows[-1][0]}; bonds per day: {min(nb)} to {max(nb)}, median {q(nb, .5)}")
    out.append(f"- root mean square by day, bp: median {q(rm, .5):.2f}, 90 % {q(rm, .9):.2f}, 99 % {q(rm, .99):.2f}, 99.9 % {q(rm, .999):.2f}, highest {max(rm):.2f}")
    out.append(f"- mean by day in absolute value, bp: median {q(am, .5):.2f}, 90 % {q(am, .9):.2f}, 99 % {q(am, .99):.2f}, 99.9 % {q(am, .999):.2f}, highest {max(am):.2f}")
    by_year = {}
    for r in rows: by_year.setdefault(r[0][:4], []).append(r)
    out += ["", "By year: days, bonds per day (median), median root mean square, median absolute mean", ""]
    for y in sorted(by_year):
        rs = by_year[y]; out.append(f"- {y}: {len(rs)} days, {q([r[1] for r in rs], .5)} bonds, rms {q([r[3] for r in rs], .5):.2f} bp, |mean| {q([abs(r[2]) for r in rs], .5):.2f} bp")
    out += ["", "Days on which the curve stands far from the bonds (|mean| above 3 bp or root mean square above 6 bp): date, bonds, mean, root mean square", ""]
    bad = [r for r in rows if abs(r[2]) > 3 or r[3] > 6]
    for d, n, mu, rms, med in bad[:400]: out.append(f"- {d}: {n} bonds, mean {mu:+.2f} bp, rms {rms:.2f} bp")
    out.append(f"- total: {len(bad)} days of {len(rows)}")
(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out[:60]))
