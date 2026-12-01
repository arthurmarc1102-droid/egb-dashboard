"""Treasury bills against the swap curve: Belgian treasury certificates and Spanish Letras, yield minus the swap rate against the overnight rate
of the same maturity. Writes data/bills.json.

Yields: reference rates of Belgian treasury certificates by maturity (National Bank of Belgium, daily) and average rates of the Spanish
secondary market in Letras (Banco de Espana, table 1.3, about two days late). Swap rates: the simple rates of data/stir.json (computed from Eurex futures).
A spread is formed only on a date for which both figures exist; nothing is carried forward. The history starts with the swap curve (30 Sep 2026).
"""
import csv, datetime as dt, io, json, pathlib, re

NBB = "https://nsidisseminate-stat.nbb.be/rest/data/BE2,DF_IRTRCERT,1.0/D..?startPeriod={}"
BDE = "https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ead002.csv"
BE_MONTHS = [3, 6, 12]
ES_CODES = {"D_DTES00S7": 6, "D_DTES00U7": 12}          # Letras del Tesoro, 6 months and 1 year: market as a whole, outright spot trades
MES = {m: i + 1 for i, m in enumerate("ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC".split())}
NAMES = {"BE": ("Belgium", "treasury certificate"), "ES": ("Spain", "Letra")}


def belgium(get, start, raw_dir=None):
    """{months: {date: yield}}: reference rates of treasury certificates with a status of normal value."""
    txt = get(NBB.format(start), accept="application/vnd.sdmx.data+csv;version=1.0.0")
    if raw_dir: (pathlib.Path(raw_dir) / "nbb_treasury_certificates.csv").write_text(txt)
    out = {m: {} for m in BE_MONTHS}
    for r in csv.DictReader(io.StringIO(txt)):
        m = re.fullmatch(r"(\d+)M", r.get("IRTRCERT_MATUR") or "")
        if r.get("FREQ") != "D" or not m or int(m.group(1)) not in out or r.get("OBS_STATUS") != "A": continue
        try: out[int(m.group(1))][r["TIME_PERIOD"]] = float(r["OBS_VALUE"])
        except (ValueError, KeyError): pass
    if not any(out.values()): raise RuntimeError("no Belgian treasury certificate rate in the answer")
    return out


def spain(text, start):
    """{months: {date: yield}} from the text of table 1.3 of the Banco de Espana."""
    rows = list(csv.reader(io.StringIO(text))); col = {c: i for i, c in enumerate(rows[0])}; out = {m: {} for m in ES_CODES.values()}
    for r in rows[1:]:
        m = re.fullmatch(r"(\d{2}) ([A-Z]{3}) (\d{4})", r[0].strip()) if r else None
        if not m or m.group(2) not in MES: continue
        d = dt.date(int(m.group(3)), MES[m.group(2)], int(m.group(1))).isoformat()
        if d < start: continue
        for code, months in ES_CODES.items():
            j = col.get(code)
            try: out[months][d] = float(r[j].replace(",", "."))
            except (TypeError, ValueError, IndexError): pass
    return out


def build(get, log, stir, raw_dir=None, es_text=None):
    """stir: the dict of data/stir.json (its history gives the swap rate of each date)."""
    H = (stir or {}).get("history") or {}; dates = H.get("dates") or []; money = H.get("money") or {}
    if not dates or not money: raise RuntimeError("no money-market swap rates in the short-rate file")
    start = dates[0]; bills = {}
    try: bills["BE"] = belgium(get, start, raw_dir)
    except Exception as e: log(f"  bills: Belgium not read ({e!r})")
    try: bills["ES"] = spain(es_text if es_text else get(BDE, binary=True).decode("latin-1"), start)
    except Exception as e: log(f"  bills: Spain not read ({e!r})")
    if not bills: raise RuntimeError("no bill yield read")
    rows, series = [], {}
    for c, by in bills.items():
        for m in sorted(by):
            ois = money.get(str(m)); y = by[m]
            if not ois or not y: continue
            yl = [y.get(d) for d in dates]; sp = [None if a is None or b is None else round((a - b) * 100, 1) for a, b in zip(yl, ois)]
            last = max((i for i, v in enumerate(sp) if v is not None), default=None)
            if last is None: continue
            country, kind = NAMES[c]; key = f"{c}_{m}M"
            series[key] = dict(yld=yl, spread=sp)
            rows.append(dict(id=key, country=c, months=m, name=f"{country}, {m}-month {kind}", date=dates[last], yld=yl[last], ois=ois[last], spread=sp[last], points=sum(v is not None for v in sp)))
    if not rows: raise RuntimeError("no date with both a bill yield and a swap rate")
    asof = max(r["date"] for r in rows)
    log(f"bills against the swap curve to {asof}: " + "; ".join(f"{r['id']} {r['yld']:.2f} % against {r['ois']:.3f} %, {r['spread']:+.1f} bp on {r['date']} ({r['points']} dates)" for r in rows))
    note = ("Yield of a treasury bill minus the swap rate against the euro short-term rate of the same maturity. Belgium: reference rates of treasury certificates published by the National Bank of Belgium. "
            "Spain: average rates of the secondary market in Letras published by the Banco de Espana, about two days late; they are averages of the trades of the day in a maturity bucket, so they move more than a quoted rate. "
            "Swap rates: simple rates (actual/360) from the settlement date, computed on this site from Eurex futures, not quoted swaps: the overnight path priced by the ECB dated futures compounded day by day up to nine months, the chain of three-month futures at twelve. "
            "Bill yields are midday or daily-average figures and the futures settle at 17:15, so a spread mixes two times of the day. No free daily source was found for German, French or Italian bills.")
    return dict(asof=asof, sources=["nbb_tc", "bde_yields", "eurex_stir"], note=note, rows=rows, history=dict(dates=dates, ois={str(m): money[str(m)] for m in sorted({r["months"] for r in rows})}, series=series))


def write(obj, path):
    pathlib.Path(path).write_text(json.dumps(obj, separators=(",", ":")) + "\n")
