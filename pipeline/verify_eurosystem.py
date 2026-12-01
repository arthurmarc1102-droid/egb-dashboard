"""Checks of data/eurosystem.json. The two ECB files kept under data/raw are read again here with a second, simpler reader
(first row that starts with the issuer's name; its last filled cell is the cumulative figure, the one before it the latest month),
and the figures of the data file are compared with it. Then the internal sums: months against cumulative, issuers against Total."""
import csv, datetime as dt, io, json


def cell(x):
    x = x.replace(",", "").strip()
    return float(x) if x not in ("", "-") else None


def first_row(path, name):
    """Cells of the first row whose first cell is the name: the block of net purchases comes first in both files."""
    for r in csv.reader(io.StringIO(path.read_text())):
        if r and r[0].strip() == name: return [c for c in (cell(x) for x in r[1:]) if c is not None]
    return None


def run(D, FAIL, WARN, OK, today):
    f = D / "eurosystem.json"
    if not f.exists(): WARN.append("Eurosystem holdings: no data file, the section is hidden"); return
    E = json.load(open(f)); ds = E.get("dates") or []; rows = E.get("rows") or []; by = {r["code"]: r for r in rows}
    if len(ds) < 100 or ds != sorted(set(ds)): FAIL.append(f"{len(ds)} months, or months not sorted"); return
    if E.get("asof") != ds[-1]: FAIL.append(f"date of the file {E.get('asof')} is not its last month {ds[-1]}")
    if any(dt.date.fromisoformat(d).day < 28 for d in ds): FAIL.append("a date that is not a month end")
    age = (today - dt.date.fromisoformat(ds[-1])).days
    if age > 100: FAIL.append(f"last month {ds[-1]} is {age} days old")
    elif age > 70: WARN.append(f"Eurosystem holdings: last month {ds[-1]} is {age} days old (the ECB publishes each month with a delay of a few weeks)")
    if "TOT" not in by or "DE" not in by: FAIL.append("no Total or no Germany row"); return
    z = lambda a: [0 if v is None else v for v in a]
    for r in rows:
        for k, c in (("pspp_net", "pspp"), ("pepp_net", "pepp")):
            a = r.get(k) or []
            if len(a) != len(ds): FAIL.append(f"{r['code']} {k}: {len(a)} values for {len(ds)} months"); continue
            if r.get(c) is None:
                if any(v is not None for v in a): FAIL.append(f"{r['code']} {k}: months without a cumulative figure")
                continue
            if abs(sum(z(a)) - r[c]) > 12: FAIL.append(f"{r['code']} {c}: months add up to {sum(z(a)):.0f}, cumulative {r[c]:.0f}")
        for k in ("wam_pspp", "wam_pepp", "wam_pspp_eligible"):
            if r.get(k) is not None and not 0 <= r[k] < 25: FAIL.append(f"{r['code']} {k}: {r[k]} years")
    for k in ("pspp_net", "pepp_net"):
        for i, d in enumerate(ds):
            s = sum(z(r[k])[i] for r in rows if r["code"] != "TOT"); t = z(by["TOT"][k])[i]
            if abs(s - t) > 12: FAIL.append(f"{k} {d}: issuers add up to {s:.0f}, Total {t:.0f}"); break
    # second reader of the raw files
    n = 0
    for prog, names in (("pspp", {"DE": "Germany", "FR": "France", "IT": "Italy", "ES": "Spain", "TOT": "Total"}), ("pepp", {"DE": "Germany", "FR": "France", "IT": "Italy", "ES": "Spain", "GR": "Greece", "TOT": "Total"})):
        raw = D / "raw" / f"ecb_{prog}_history.csv"
        if not raw.exists(): WARN.append(f"Eurosystem holdings: raw file of the {prog.upper()} not kept, second reading skipped"); continue
        for code, name in names.items():
            c = first_row(raw, name)
            if c is None or code not in by: FAIL.append(f"{prog} {name}: not found by the second reader"); continue
            r = by[code]
            if abs(c[-1] - r[prog]) > 0.5 or abs(c[-2] - z(r[prog + "_net"])[-1]) > 0.5: FAIL.append(f"{prog} {name}: file {c[-2]:.0f} and {c[-1]:.0f}, data {z(r[prog + '_net'])[-1]:.0f} and {r[prog]:.0f}")
            n += 1
    if not FAIL:
        t = by["TOT"]
        OK.append(f"Eurosystem holdings to {ds[-1]}: {len(rows) - 2} countries over {len(ds)} months, months add up to the cumulative figures and issuers to the Total within EUR 12 mn; "
                  f"{n} figures read again from the ECB files by a second reader; Total {(t['pspp'] + t['pepp']) / 1000:,.1f} bn, last month {(z(t['pspp_net'])[-1] + z(t['pepp_net'])[-1]) / 1000:+,.1f} bn")
