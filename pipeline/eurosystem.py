"""Eurosystem holdings of public sector bonds, by country and by month: the two purchase programmes of the ECB.

Two history files of the ECB are read, as they are: monthly net purchases since the start of each programme, the cumulative figure, and the weighted
average maturity of the holdings. All amounts are in EUR millions, as published. Nothing is estimated: the holdings at an earlier month are the running
sum of the monthly net purchases, and each run checks that this sum gives back the cumulative figure of the file (within rounding).
"""
import csv, datetime as dt, io, json, pathlib

FILES = {"pspp": "https://www.ecb.europa.eu/mopo/pdf/PSPP_breakdown_history.csv",
         "pepp": "https://www.ecb.europa.eu/mopo/pdf/PEPP_public_sector_securities_breakdown_history.csv"}
NAMES = {"Austria": "AT", "Belgium": "BE", "Cyprus": "CY", "Germany": "DE", "Estonia": "EE", "Spain": "ES", "Finland": "FI", "France": "FR", "Greece": "GR", "Ireland": "IE",
         "Italy": "IT", "Lithuania": "LT", "Luxembourg": "LU", "Latvia": "LV", "Malta": "MT", "Netherlands": "NL", "the Netherlands": "NL", "Portugal": "PT", "Slovenia": "SI",
         "Slovakia": "SK", "Supranationals": "SNAT", "Total": "TOT"}
LABEL = {"NL": "Netherlands", "SNAT": "Supranationals", "TOT": "Total"}
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
ROUNDING = 12          # EUR millions: largest gap accepted between the sum of the months and the cumulative figure of the file (the months are rounded)


def num(x):
    x = x.replace(",", "").strip()
    return None if x in ("", "-") else float(x)


def month_end(label):
    """'31/10/2026' or 'Oct-26' -> '2026-10-31'."""
    label = label.strip()
    if "/" in label: d, m, y = (int(v) for v in label.split("/")); first = dt.date(y, m, 1)
    else: m, y = label.split("-"); first = dt.date(2000 + int(y), MONTHS[m[:3]], 1)
    return ((first.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)).isoformat()


def parse(text):
    """One history file -> ({code: {name, net: {month end: EUR mn}, cum, wam}}, months). The file holds blocks separated by a header row of dates:
    net purchases first (with the cumulative figure in its last column), then the average maturity of the holdings, then that of the eligible bonds."""
    rows = list(csv.reader(io.StringIO(text))); blocks = []
    for i, r in enumerate(rows):
        if not r[0].strip() and sum(1 for c in r if c.strip()) > 5: blocks.append(i)        # a header: empty first cell, dates after it
    if len(blocks) < 2: raise ValueError(f"{len(blocks)} header rows found, at least 2 expected")
    def block(i):
        hdr = rows[i]; cols = [j for j, c in enumerate(hdr) if c.strip()]; body = {}
        for r in rows[i + 1:]:
            name = r[0].strip()
            if name not in NAMES: break
            body[NAMES[name]] = (name, r)
        return hdr, cols, body
    hdr, cols, body = block(blocks[0])
    if "umulative" not in hdr[cols[-1]]: raise ValueError(f"last column of the first block is {hdr[cols[-1]]!r}, not the cumulative figure")
    months = [month_end(hdr[j]) for j in cols[:-1]]
    if months != sorted(set(months)): raise ValueError("months not in order")
    whdr, wcols, wbody = block(blocks[1]); eh, ecols, ebody = block(blocks[2]) if len(blocks) > 2 else (None, [], {})
    out = {}
    for code, (name, r) in body.items():
        net = {m: num(r[j]) for m, j in zip(months, cols[:-1])}
        if any(v is None for v in net.values()): raise ValueError(f"{name}: a month without a figure")
        cum = num(r[cols[-1]]); gap = sum(net.values()) - cum
        if abs(gap) > ROUNDING: raise ValueError(f"{name}: the months add up to {sum(net.values()):.0f}, the file says {cum:.0f}")
        w = num(wbody[code][1][wcols[-1]]) if code in wbody else None; e = num(ebody[code][1][ecols[-1]]) if code in ebody else None
        out[code] = dict(name=LABEL.get(code, name), net=net, cum=cum, wam=w, wam_eligible=e,
                         wam_date=month_end(whdr[wcols[-1]]) if code in wbody else None)
    if "TOT" not in out: raise ValueError("no Total row")
    for m in months:          # the countries of a month add up to its Total
        s = sum(v["net"][m] for c, v in out.items() if c != "TOT")
        if abs(s - out["TOT"]["net"][m]) > ROUNDING: raise ValueError(f"{m}: the rows add up to {s:.0f}, Total says {out['TOT']['net'][m]:.0f}")
    return out, months


def build(get, log, raw_dir, prev=None):
    """Downloads the two files (kept as downloaded under raw_dir) and returns the data of data/eurosystem.json."""
    parsed = {}
    for prog, url in FILES.items():
        txt = get(url); (pathlib.Path(raw_dir) / f"ecb_{prog}_history.csv").write_text(txt)
        parsed[prog] = parse(txt)
    (pspp, m1), (pepp, m2) = parsed["pspp"], parsed["pepp"]
    if m1[-1] != m2[-1]: log(f"Eurosystem holdings: the two files do not end on the same month ({m1[-1]}, {m2[-1]}); months up to {min(m1[-1], m2[-1])} are kept")
    last = min(m1[-1], m2[-1]); months = [m for m in m1 if m <= last]
    order = ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "FI", "IE", "GR"]; codes = order + sorted(c for c in set(pspp) | set(pepp) if c not in order + ["SNAT", "TOT"]) + ["SNAT", "TOT"]
    rows = []
    for c in codes:
        a, b = pspp.get(c), pepp.get(c)
        if not a and not b: continue
        rows.append(dict(code=c, name=(a or b)["name"],
                         pspp_net=[a["net"].get(m) if a else None for m in months], pepp_net=[b["net"].get(m) if b else None for m in months],
                         pspp=a["cum"] if a and m1[-1] == last else (sum(v for k, v in a["net"].items() if k <= last) if a else None),
                         pepp=b["cum"] if b and m2[-1] == last else (sum(v for k, v in b["net"].items() if k <= last) if b else None),
                         wam_pspp=a["wam"] if a else None, wam_pspp_eligible=a["wam_eligible"] if a else None, wam_pepp=b["wam"] if b else None, wam_pepp_eligible=b["wam_eligible"] if b else None))
    tot = next(r for r in rows if r["code"] == "TOT")
    f = lambda v: f"{v / 1000:,.1f}"
    log(f"Eurosystem holdings to {last}: {len(rows) - 2} countries, PSPP {f(tot['pspp'])} bn, PEPP public sector {f(tot['pepp'])} bn; last month {f(tot['pspp_net'][-1])} and {f(tot['pepp_net'][-1])} bn; "
        + ", ".join(f"{r['code']} {f((r['pspp'] or 0) + (r['pepp'] or 0))}" for r in rows[:4]))
    note = ("Public sector bonds held by the Eurosystem under its two purchase programmes, the PSPP (since March 2015) and the public sector part of the PEPP (since March 2020), in EUR millions as the ECB publishes them. "
            "A month shows the net purchases of that month: purchases minus redemptions. Reinvestments stopped (PSPP in July 2023, PEPP at the end of 2024), so a negative month is bonds that matured and were not replaced. "
            "Holdings are the cumulative net purchases of the ECB file (the cost of the purchases minus the nominal amounts redeemed), not a market value; the holdings of an earlier month are the running sum of the months, which gives back that cumulative figure within rounding. "
            "The weighted average maturity is the one the ECB publishes for the latest month.")
    return dict(asof=last, sources=["ecb_holdings"], note=note, unit="EUR millions", dates=months, rows=rows)


def write(obj, path):
    """indent=1, each monthly array on one line."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@array-{len(held) - 1}@@"
    slim = dict(obj, dates=hold(obj["dates"]), rows=[dict(r, pspp_net=hold(r["pspp_net"]), pepp_net=hold(r["pepp_net"])) for r in obj["rows"]])
    txt = json.dumps(slim, indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)
