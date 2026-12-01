"""Benchmark government bond yields at the close, at 5 and 10 years, daily: France, and four markets outside the eight euro area countries of the
site (Finland, the United States, the United Kingdom, Japan). Writes data/world.json and keeps data/raw/riksbank_world.csv.

France is here beside its TEC indices of the main file: the TEC is taken at 11:00 and compared with the German curve of the Bundesbank, also a midday
figure; the benchmark yields of this file are closing levels of one source, so the French spread to Germany formed here has both legs at the same time
and built the same way, like the spreads quoted in the press. Its series carry the suffix _RB so that they never replace the TEC series.

Source of the yields shown: Sveriges Riksbank (SWEA interface), which redistributes benchmark yields that originate from LSEG. The German yields
of the same source are read with them, so that a spread to Germany compares two yields built the same way and taken at the same time.

Each run also downloads two official series and measures how far the Riksbank figures stand from them over the last year of common days:
the par yields of the Bank of England for the United Kingdom and the constant-maturity yields of the Ministry of Finance for Japan.
The United States was compared once by hand (1 Dec 2026, Federal Reserve H.15, November 2026): no official US file answered the download tests,
and the terms of the St. Louis Fed site do not allow automatic reading without its interface and a key.
"""
import csv, datetime as dt, io, json, pathlib, statistics, time

START = "2015-01-01"
RB = "https://api.riksbank.se/swea/v1/Observations/"
SERIES = [("FR", 5), ("FR", 10), ("FI", 10), ("US", 5), ("US", 10), ("GB", 5), ("GB", 10), ("JP", 5), ("JP", 10)]          # shown
SUFFIX = {"FR": "_RB"}                # a country that also has series in the main file: its ids here carry a suffix
REFS = [("DE", 5), ("DE", 10)]                                                                      # German leg of the spreads
GROUPS = {5: 99, 10: 100}                                                                          # Riksbank groups: international government bonds, 5 and 10 years
NAMES = {"FR": "France", "FI": "Finland", "US": "United States", "GB": "United Kingdom", "JP": "Japan", "DE": "Germany"}
BOE = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2015&Dateto=now"
       "&SeriesCodes=IUDSNPY,IUDMNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
MOF_ALL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"
MOF_NOW = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"
ARCHIVE = "riksbank_world.csv"
PAUSE = 13          # seconds between two calls to the Riksbank: its open interface allows a few calls a minute


def sid(c, t): return f"{c}GVB{t}Y"


def riksbank(get, raw_dir, log, today, sleep=time.sleep):
    """{series id: {date: value}} since START. The archive is completed by one long call per series it lacks, then refreshed by two short calls (one per group)."""
    path = pathlib.Path(raw_dir) / ARCHIVE; arch = {}
    if path.exists():
        for r in csv.DictReader(open(path)): arch.setdefault(r["series"], {})[r["date"]] = float(r["value"])
    want = [sid(c, t) for c, t in SERIES + REFS]; calls = 0
    for s in want:
        if len(arch.get(s, {})) >= 250: continue
        sleep(PAUSE); calls += 1
        rows = json.loads(get(f"{RB}{s}/{START}/{today.isoformat()}"))
        arch[s] = {r["date"]: float(r["value"]) for r in rows if r.get("value") is not None}
    since = (today - dt.timedelta(days=45)).isoformat()
    for g in GROUPS.values():
        sleep(PAUSE); calls += 1
        try: rows = json.loads(get(f"{RB}ByGroup/{g}/{since}/{today.isoformat()}"))
        except Exception as e: log(f"  other markets: group {g} of the Riksbank not read ({e!r}); archive used"); continue
        for r in rows:
            if r.get("seriesId") in want and r.get("value") is not None: arch.setdefault(r["seriesId"], {})[r["date"]] = float(r["value"])
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["series", "date", "value"])
        for s in sorted(arch):
            for d in sorted(arch[s]): w.writerow([s, d, arch[s][d]])
    miss = [s for s in want if not arch.get(s)]
    if miss: raise RuntimeError(f"no value for {miss}")
    return {s: arch[s] for s in want}, calls


def boe(get):
    """Bank of England, nominal par yields of gilts at 5 and 10 years: {tenor: {date: value}}."""
    out = {5: {}, 10: {}}
    for r in csv.DictReader(io.StringIO(get(BOE))):
        try: d = dt.datetime.strptime(r["DATE"].strip(), "%d %b %Y").date().isoformat()
        except (KeyError, ValueError): continue
        for t, k in ((5, "IUDSNPY"), (10, "IUDMNPY")):
            try: out[t][d] = float(r[k])
            except (KeyError, ValueError, TypeError): pass
    if len(out[10]) < 250: raise RuntimeError(f"{len(out[10])} days of 10-year par yields")
    return out


def mof(get):
    """Ministry of Finance Japan, constant-maturity yields at 5 and 10 years: {tenor: {date: value}}. Two files: the history to the end of last month, the current month."""
    out = {5: {}, 10: {}}
    for url in (MOF_ALL, MOF_NOW):
        rows = list(csv.reader(io.StringIO(get(url)))); hdr = next((r for r in rows if r and r[0].strip() == "Date"), None)
        if not hdr: raise RuntimeError("no header row in " + url.rsplit("/", 1)[1])
        col = {t: hdr.index(f"{t}Y") for t in out}
        for r in rows:
            p = r[0].strip().split("/") if r else []
            if len(p) != 3 or not p[0].isdigit() or int(p[0]) < 2015: continue
            d = f"{int(p[0]):04d}-{int(p[1]):02d}-{int(p[2]):02d}"
            for t, j in col.items():
                try: out[t][d] = float(r[j])
                except (ValueError, IndexError): pass
    if len(out[10]) < 250: raise RuntimeError(f"{len(out[10])} days of 10-year yields")
    return out


def compare(a, b, last=250):
    """Riksbank series a against official series b on their last common days: count, mean and largest gap in bp, correlation of the daily changes."""
    ds = sorted(set(a) & set(b))[-last:]
    if len(ds) < 20: return None
    gap = [(a[d] - b[d]) * 100 for d in ds]; da = [a[y] - a[x] for x, y in zip(ds, ds[1:])]; db = [b[y] - b[x] for x, y in zip(ds, ds[1:])]
    return dict(days=len(ds), first=ds[0], last=ds[-1], mean_bp=round(statistics.mean(gap), 1), max_bp=round(max(abs(g) for g in gap), 1),
                last_bp=round(gap[-1], 1), official=b[ds[-1]], corr=round(statistics.correlation(da, db), 3))


def build(get, log, raw_dir, prev=None, today=None, sleep=time.sleep, tec=None):
    """tec: {5: {date: value}, 10: {...}}, the French TEC indices of the main file, to measure how far the French benchmark yield stands from them."""
    today = today or dt.date.today()
    rb, calls = riksbank(get, raw_dir, log, today, sleep)
    ser = lambda c, t: dict(id=f"{c}_{t}Y{SUFFIX.get(c, '')}", country=c, name=f"{NAMES[c]} {t}Y", tenor=t, dates=sorted(rb[sid(c, t)]), values=[round(rb[sid(c, t)][d], 4) for d in sorted(rb[sid(c, t)])])
    series = [dict(ser(c, t), ref=f"DE_{t}Y") for c, t in SERIES]; refs = [ser(c, t) for c, t in REFS]
    checks, official = [], {}
    for name, fn, country, label in (("Bank of England", boe, "GB", "par yield of the Bank of England"), ("Ministry of Finance Japan", mof, "JP", "constant-maturity yield of the Ministry of Finance")):
        try: official[country] = fn(get)
        except Exception as e: log(f"  other markets: {name} not read ({e!r}); its comparison is left out of this run"); continue
        for t in (5, 10):
            c = compare(rb[sid(country, t)], official[country][t])
            if c: checks.append(dict(id=f"{country}_{t}Y", against=label, **c))
    for t in (5, 10):          # France against its TEC index: an index taken at 11:00 against a closing level, so the day-to-day gap is partly a matter of time
        c = compare(rb[sid("FR", t)], (tec or {}).get(t) or {})
        if c: checks.append(dict(id=f"FR_{t}Y_RB", against="TEC index of Euronext Paris (taken at 11:00)", **c))
    asof = max(s["dates"][-1] for s in series)
    log(f"other markets to {asof}: {calls} Riksbank calls; " + ", ".join(f"{s['id']} {s['values'][-1]} ({s['dates'][-1]})" for s in series)
        + "; official comparisons: " + ("; ".join(f"{c['id']} {c['mean_bp']:+.1f} bp on average, {c['max_bp']} at most over {c['days']} days" for c in checks) or "none"))
    note = ("Benchmark yields at the close of France, Finland, the United States, the United Kingdom and Japan, redistributed by Sveriges Riksbank; the data originate from LSEG. "
            "France is also in the main tables through its TEC indices, taken at 11:00: the line here is the closing level of the benchmark bond, and its spread to Germany has both legs at the close. "
            "A spread to Germany uses the German benchmark yield of the same source: both legs are built the same way and taken at the same time, and compounding conventions are left as each market quotes them. "
            "These are benchmark bonds, not fitted curves: the yield jumps by a few basis points when the benchmark bond changes. "
            "Each run measures the gap to official series: the par yields of the Bank of England, the constant-maturity yields of the Ministry of Finance Japan and the French TEC indices; the figures are in the table.")
    return dict(asof=asof, sources=["riksbank_world", "boe_yields", "mof_jgb"], note=note, series=series, refs=refs, checks=checks)


def write(obj, path):
    """indent=1, each array of dates or values on one line."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@array-{len(held) - 1}@@"
    flat = lambda s: dict(s, dates=hold(s["dates"]), values=hold(s["values"]))
    txt = json.dumps(dict(obj, series=[flat(s) for s in obj["series"]], refs=[flat(s) for s in obj["refs"]]), indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)
