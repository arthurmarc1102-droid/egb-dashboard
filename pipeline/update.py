"""Daily update of the EGB Dashboard, run by GitHub Actions.

1. Downloads every source (full history since 2015 where the source has it).
2. Keeps archives in data/raw/ for sources that only show a short window (Eurex: about 44 trading days, news feeds).
3. Writes data/market.json, data/futures.json, data/news.json for the page.
4. Compares the result with the double-read snapshot of 19 Nov 2026 and writes data/raw/update_log.txt.
A source that fails keeps its previous values: nothing is filled in or estimated.
"""
import csv, datetime as dt, io, json, math, pathlib, re, sys, time, urllib.request, zipfile, xml.etree.ElementTree as ET
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA, RAW = ROOT / "data", ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
START = "2015-01-01"
UA = {"User-Agent": "egb-dashboard/1.0 (+https://github.com/arthurmarc1102-droid/egb-dashboard)"}
BBK = "https://api.statistiken.bundesbank.de/rest/data"
LOG = []
def log(*a): LOG.append(" ".join(str(x) for x in a)); print(*a, flush=True)


def get(url, binary=False, tries=3, accept=None):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **({'Accept': accept} if accept else {})}), timeout=120) as r:
                b = r.read()
                return b if binary else b.decode("utf-8-sig", "replace")
        except Exception as e:
            log(f"  retry {i+1} {url[:90]}: {e}"); time.sleep(3 * (i + 1))
    raise RuntimeError(f"download failed: {url}")


def num(x):
    x = (x or "").strip().replace(",", ".")
    try: return float(x)
    except ValueError: return None


def sdmx(js):
    """SDMX-JSON 1.0 -> {series key tuple: {date: value}}"""
    st = js["data"]["structure"]["dimensions"]; dims = st["series"]; obs = st["observation"][0]["values"]
    out = {}
    for key, s in js["data"]["dataSets"][0]["series"].items():
        ids = tuple(dims[k]["values"][int(i)]["id"] for k, i in enumerate(key.split(":")))
        out[ids] = {obs[int(o)]["id"]: float(v[0]) for o, v in (s.get("observations") or {}).items() if v and v[0] is not None}        # a series can come without observations (no value in the period asked)
    return out


# ---------------------------------------------------------------- sources
DE_TENORS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30]
FR_TENORS = [1, 2, 3, 5, 7, 10, 15, 20, 25, 30]
BE_TENORS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30]
ES_CODES = {"D_G0B1F0ZN": 3, "D_G0B1F0ZO": 5, "D_G0B1F0ZP": 10, "D_G0B1F0ZQ": 15}
# Banca d'Italia, table BMK0200: gross yield to maturity of the benchmark BTP of each maturity, daily. Codes checked on 2 Dec 2026 against the text of
# "Mercato finanziario" of 15 Oct 2026 (September averages of the 3, 10 and 30-year benchmarks: 3.56, 4.36 and 5.01 %, the monthly table BMK0100 rounded);
# 205 is the 5-year by the same code pattern. The CTZ series (001A) stops in August 2021 and the CCT (035A) is a floating-rate note: neither is loaded.
IT_CODES = {"MFN_BMK.D.020.922.0.EUR.203": 3, "MFN_BMK.D.020.922.0.EUR.205": 5, "MFN_BMK.D.020.922.0.EUR.210": 10, "MFN_BMK.D.020.922.0.EUR.230": 30}
BDI = "https://a2a.bancaditalia.it/infostat/dataservices/export/EN/CSV/DATA/CUBE/BANKITALIA/DIFF/{}"
EZ = ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT"]


def fetch_de():
    keys = "+".join(f"R{t:02d}XX" for t in DE_TENORS)
    d = sdmx(json.loads(get(f"{BBK}/BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.{keys}.R.A.A._Z._Z.A?format=sdmx_json&lang=en&startPeriod={START}")))
    out = {}
    for k, v in d.items():
        t = int(next(x for x in k if re.fullmatch(r"R\d\dXX", x))[1:3]); out[t] = v
    return out


SV = ("B0", "B1", "B2", "B3", "T1", "T2")


def fetch_de_params():
    """Bundesbank: the six parameters of the Svensson curve of each day, {date: {B0, B1, B2, B3, T1, T2}}. Days without the six are left out."""
    d = sdmx(json.loads(get(f"{BBK}/BBSIS/D.I.ZST..EUR.S1311.B.A604._Z.R.A.A._Z._Z.A?format=sdmx_json&lang=en&startPeriod={START}")))
    out = {}
    for k, v in d.items():
        name = next((x for x in k if x in SV), None)
        if name is None: continue
        for day, x in v.items(): out.setdefault(day, {})[name] = x
    return {day: q for day, q in out.items() if len(q) == 6 and q["T1"] > 0 and q["T2"] > 0}


def svensson_zero(q, t):
    """Zero-coupon rate in % at t years from the Svensson parameters."""
    a, b = t / q["T1"], t / q["T2"]; ea, eb = math.exp(-a), math.exp(-b)
    return q["B0"] + q["B1"] * (1 - ea) / a + q["B2"] * ((1 - ea) / a - ea) + q["B3"] * ((1 - eb) / b - eb)


def svensson_par(q, T):
    """Par yield in % of a bond of T years paying once a year, zero rates compounded once a year. This is the convention that gives back the par yields
    the Bundesbank publishes: tested on 1 Dec 2026 on 1,055 published values (211 days, 1, 2, 5, 10 and 30 years), all equal after rounding to two decimals."""
    d = [(1 + svensson_zero(q, k) / 100) ** -k for k in range(1, T + 1)]
    return 100 * (1 - d[-1]) / sum(d)


def refine_de(pub, params, T):
    """Published two-decimal par yields of one maturity -> the same days with four decimals where the day's parameters give a value that rounds to the
    published one. Any other day keeps the published figure. Returns (values, days refined, days where the recomputed value does not round to it)."""
    out, n, off = {}, 0, []
    for day, v in pub.items():
        q = params.get(day)
        if q:
            x = svensson_par(q, T)
            if abs(x - v) <= 0.005 + 1e-7: out[day] = round(x, 4); n += 1; continue        # a value exactly half-way rounds to the published figure too
            off.append((day, v, round(x, 4)))
        out[day] = v
    return out, n, off


def fetch_estr():
    d = sdmx(json.loads(get(f"{BBK}/BBMMB/D.EU000A2X2A25.WT?format=sdmx_json&lang=en&startPeriod=2019-10-01")))
    return next(iter(d.values()))


def fetch_fr():
    txt = get("https://webstat.banque-france.fr/export/csv-columns/fr/selection/5385693")
    rows = list(csv.reader(io.StringIO(txt), delimiter=";"))
    codes = next(r for r in rows if r and r[0].startswith("Code"))
    ten = [int(re.search(r"FRMOYTEC(\d+)", c).group(1)) if "FRMOYTEC" in c else None for c in codes]
    out = defaultdict(dict)
    for r in rows:
        if not r or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[0]) or r[0] < START: continue
        for t, v in zip(ten[1:], r[1:]):
            if t in FR_TENORS and num(v) is not None: out[t][r[0]] = num(v)
    return out


MES = dict(ENE=1, FEB=2, MAR=3, ABR=4, MAY=5, JUN=6, JUL=7, AGO=8, SEP=9, OCT=10, NOV=11, DIC=12)
ES_RAW = {}         # text of the Banco de Espana table, kept for the bills module of the same run
def fetch_es():
    txt = get("https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ead002.csv", binary=True).decode("latin-1"); ES_RAW["txt"] = txt
    rows = list(csv.reader(io.StringIO(txt)))
    col = {c: i for i, c in enumerate(rows[0])}
    out = defaultdict(dict)
    for r in rows[1:]:
        m = re.fullmatch(r"(\d{2}) ([A-Z]{3}) (\d{4})", r[0].strip()) if r else None
        if not m or m.group(2) not in MES: continue
        d = dt.date(int(m.group(3)), MES[m.group(2)], int(m.group(1))).isoformat()
        if d < START: continue
        for code, t in ES_CODES.items():
            v = num(r[col[code]]) if col.get(code) is not None and col[code] < len(r) else None
            if v is not None: out[t][d] = v
    return out


def fetch_be():
    """National Bank of Belgium, NBB.Stat dataflow DF_IROLOBE2: average yield on OLOs with a fixed residual term, daily."""
    txt = get(f"https://nsidisseminate-stat.nbb.be/rest/data/BE2,DF_IROLOBE2,1.0/D..F?startPeriod={START}", accept="application/vnd.sdmx.data+csv;version=1.0.0")
    out = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(txt)):
        m = re.fullmatch(r"(\d+)Y", r.get("IROLOBE2_MATUR", "")); v = num(r.get("OBS_VALUE", ""))
        if m and int(m.group(1)) in BE_TENORS and v is not None and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("TIME_PERIOD", "")): out[int(m.group(1))][r["TIME_PERIOD"]] = v
    if not out: raise RuntimeError("no Belgian yield in the answer")
    return out


PT_URL = "https://bpstat.bportugal.pt/data/v1/domains/26/datasets/690b7b36fd36c0dbe249c48cbbc39524/?lang=EN"
def fetch_pt():
    """Banco de Portugal, BPstat: yield on fixed-rate Treasury bonds by residual maturity, daily (JSON-stat). Data originate from LSEG."""
    js = json.loads(get(PT_URL)); ids, size = js["id"], js["size"]
    pos = {k: i for i, k in enumerate(ids)}; dims = js["dimension"]
    stride = [1] * len(size)
    for i in range(len(size) - 2, -1, -1): stride[i] = stride[i + 1] * size[i + 1]
    per = dims["40"]["category"]; mat = dims["45"]["category"]; dates = dims["reference_date"]["category"]["index"]
    daily = per["index"].index(next(k for k, v in per["label"].items() if v == "Daily"))
    out = defaultdict(dict)
    for mi, code in enumerate(mat["index"]):
        t = int(re.match(r"(\d+) years?", mat["label"][code]).group(1))
        base = daily * stride[pos["40"]] + mi * stride[pos["45"]]
        for di, d in enumerate(dates):
            v = js["value"].get(str(base + di))
            if v is not None and d >= START: out[t][d] = float(v)
    if not out: raise RuntimeError("no Portuguese yield in the answer")
    return out


RB = "https://api.riksbank.se/swea/v1/Observations/{}/" + START + "/{}"
def fetch_nl():
    """Sveriges Riksbank, SWEA API: Netherlands government bond yields at 5 and 10 years, daily. Data originate from LSEG (Refinitiv)."""
    out = {}
    for c in ("NL", "DE"):          # Germany from the same source: the Dutch spread compares two benchmark yields built the same way
        for t in (5, 10):
            rows = json.loads(get(RB.format(f"{c}GVB{t}Y", dt.date.today().isoformat())))
            out[(c, t)] = {r["date"]: float(r["value"]) for r in rows if r.get("value") is not None}
            time.sleep(1.2)
    if not all(out.values()): raise RuntimeError("no Dutch or German yield in the answer")
    return out


def bdi_table(cube):
    """Banca d'Italia, statistical database (BDS): one table from its export service, a zip holding one CSV file (';' separated, dates YYYY/MM/DD, newest
    first, one column per series, values as published). Returns ({series code: {date: value}}, name of the file in the zip, which starts with the time the
    bank produced it)."""
    z = zipfile.ZipFile(io.BytesIO(get(BDI.format(cube), binary=True)))
    name = z.namelist()[0]; rows = list(csv.reader(io.StringIO(z.read(name).decode("utf-8-sig")), delimiter=";"))
    head, out = rows[0], {h: {} for h in rows[0][1:]}
    for r in rows[1:]:
        if not r or not re.fullmatch(r"\d{4}/\d{2}/\d{2}", r[0]): continue
        for h, v in zip(head[1:], r[1:]):
            if v.strip(): out[h][r[0].replace("/", "-")] = float(v)
    return out, name


def fetch_it():
    """Banca d'Italia, table BMK0200: daily gross yields of the benchmark BTPs at 3, 5, 10 and 30 years (elaborations of the bank on prices of the MTS market).
    The bank refreshes the file once a month, with the values to the end of the month before. Its monthly table BMK0100 (the average of the daily values,
    as the bank describes it) is read too and archived for the checks. Both are archived as read, from 2015, in data/raw/."""
    tab, name = bdi_table("BMK0200")
    out = {t: {d: v for d, v in tab.get(code, {}).items() if d >= START} for code, t in IT_CODES.items()}
    if not all(out.values()): raise RuntimeError(f"no Italian yield in the answer ({name})")
    made = re.match(r"(\d{8})_(\d{6})", name)
    try:
        mon, mname = bdi_table("BMK0100")
        with open(RAW / "bdi_bmk0100.csv", "w") as f:
            f.write(f"# Banca d'Italia, table BMK0100, monthly averages of the benchmark yields, in %, as published (file {mname})\nmonth;" + ";".join(str(t) for t in IT_CODES.values()) + "\n")
            mcodes = [c.replace(".D.", ".M.") for c in IT_CODES]
            for m in sorted({d for c in mcodes for d in mon.get(c, {}) if d >= START}):
                f.write(m[:7] + ";" + ";".join("" if m not in mon.get(c, {}) else repr(mon[c][m]) for c in mcodes) + "\n")
    except Exception as e: log(f"  Italy: monthly table BMK0100 not read ({e!r}); the check against it uses the archive")
    with open(RAW / "bdi_bmk0200.csv", "w") as f:
        f.write(f"# Banca d'Italia, table BMK0200, gross yields of the benchmark BTPs, in %, as published (file {name})\ndate;" + ";".join(str(t) for t in IT_CODES.values()) + "\n")
        for d in sorted({x for v in out.values() for x in v}): f.write(d + ";" + ";".join("" if d not in out[t] else repr(out[t][d]) for t in IT_CODES.values()) + "\n")
    log(f"  Italy: file {name} of Banca d'Italia" + (f", produced on {made.group(1)[:4]}-{made.group(1)[4:6]}-{made.group(1)[6:]}" if made else ""))
    return out


def fetch_monthly():
    q = "&".join(f"geo={g}" for g in EZ)
    js = json.loads(get(f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/irt_lt_mcby_m?format=JSON&{q}&sinceTimePeriod=2015-01"))
    geo = js["dimension"]["geo"]["category"]["index"]; tim = js["dimension"]["time"]["category"]["index"]; nt = len(tim)
    inv_g = {v: k for k, v in geo.items()}; inv_t = {v: k for k, v in tim.items()}
    out = defaultdict(dict)
    for k, v in js["value"].items():
        k = int(k); out[inv_g[k // nt]][inv_t[k % nt] + "-01"] = v
    return out


# ---------------------------------------------------------------- Eurex
# code, id of the product in the Eurex statistics, name, issuer, notional coupon in %. Names, coupons and terms: Eurex contract specifications.
PRODUCTS = [("FGBS", 34678, "Euro-Schatz", "DE", 6), ("FGBM", 34670, "Euro-Bobl", "DE", 6), ("FGBL", 34656, "Euro-Bund", "DE", 6),
            ("FGBX", 42066, "Euro-Buxl", "DE", 4), ("FOAT", 34684, "Euro-OAT", "FR", 6), ("FBTS", 42076, "Short-Term Euro-BTP", "IT", 6),
            ("FBTM", 70008, "Mid-Term Euro-BTP", "IT", 6), ("FBTP", 34680, "Long-Term Euro-BTP", "IT", 6), ("FBON", 34690, "Euro-BONO", "ES", 6),
            ("FBEU", 4663138, "Euro-EU Bond", "EU", 6)]
# remaining term of the deliverable bonds on the delivery day, in years
TERMS = {"FGBS": (1.75, 2.25), "FGBM": (4.5, 5.5), "FGBL": (8.5, 10.5), "FGBX": (24.0, 35.0), "FOAT": (8.5, 10.5), "FBTS": (2.0, 3.25),
         "FBTM": (4.5, 6.0), "FBTP": (8.5, 11.0), "FBON": (8.5, 10.5), "FBEU": (8.0, 12.0)}
HALF_TICK = {"FGBS", "FBTS"}        # quoted in steps of 0.005: three decimals. Every other contract moves by 0.01 or 0.02
EUREX_CSV = RAW / "eurex_settle.csv"
EUREX_COLS = ["busdate", "product", "expiry", "settle", "volume", "open_interest"]


def eurex_archive():
    arch = {}
    if EUREX_CSV.exists():
        for r in csv.DictReader(open(EUREX_CSV)): arch[(r["busdate"], r["product"], r["expiry"])] = r
    first = json.loads(get(f"https://www.eurex.com/api/v1/overallstatistics/34656?busdate={dt.date.today():%Y%m%d}"))
    days = sorted(dt.datetime.strptime(x[:10], "%d-%m-%Y").date().isoformat() for x in first["header"]["tradingDates"])
    have = {(k[0], k[1]) for k in arch}       # by day and product: a product added later gets the days Eurex still offers
    new = 0
    for d in days:
        for code, pid, *_ in PRODUCTS:
            if (d, code) in have and d != days[-1]: continue
            try: js = json.loads(get(f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate={d.replace('-', '')}"))
            except RuntimeError: continue
            for row in js.get("dataRows", []):
                if row.get("contractType") != "M" or not row.get("dSettle"): continue
                prec = 3 if code in HALF_TICK else 2
                arch[(d, code, row["date"])] = dict(busdate=d, product=code, expiry=row["date"], settle=f"{round(row['dSettle'], prec)}",
                                                    volume=f"{int(row['volume'])}", open_interest=f"{int(row['openInt'])}"); new += 1
            time.sleep(0.2)
    with open(EUREX_CSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, EUREX_COLS); w.writeheader(); [w.writerow(arch[k]) for k in sorted(arch)]
    log(f"Eurex: {len(days)} trading days offered ({days[0]} to {days[-1]}), {new} rows fetched, archive {len(arch)} rows")
    return arch


def fetch_baskets():
    page = get("https://www.eurex.com/ex-en/data/clearing-files/notified-deliverable-bonds-conversion-factors")
    links = sorted(set(re.findall(r'href="([^"]+?\.csv)"', page)))
    link = next((l for l in links if "deliverable" in l.lower()), None)
    if not link: raise RuntimeError(f"no basket CSV link; csv links: {links[:5]}")
    txt = get(link if link.startswith("http") else "https://www.eurex.com" + link)
    (RAW / "eurex_deliverables.csv").write_text(txt)
    log("Eurex basket file:", link, "| first lines:", " || ".join(txt.splitlines()[:4])[:600])
    out = defaultdict(list)
    for line in txt.splitlines():       # format: Contract;ISIN;Coupon;Maturity;ConvFac, contract like "FGBL SI 20261208 PS"
        f = [x.strip() for x in line.split(";")]
        if line.startswith("#") or len(f) != 5 or len(f[0].split()) != 4: continue
        prod, _, expiry, _ = f[0].split(); d_, m_, y_ = f[3].split(".")
        out[(prod, expiry)].append(dict(isin=f[1], coupon=num(f[2]), maturity=f"{y_}-{m_}-{d_}", cf=num(f[4])))
    log(f"Eurex baskets parsed: {len(out)} contracts, {sum(map(len, out.values()))} bonds")
    return out


BASKET_CSV = RAW / "eurex_baskets.csv"
def basket_archive(new):
    """Every basket seen so far, by contract. Eurex drops a contract from its file when it expires, and the history of that contract still needs its bonds.
    new: baskets of the file read today (or None when it could not be read); they replace the archived ones of the same contracts."""
    arch = defaultdict(list)
    if BASKET_CSV.exists():
        for r in csv.DictReader(open(BASKET_CSV)): arch[(r["product"], r["expiry"])].append(dict(isin=r["isin"], coupon=float(r["coupon"]), maturity=r["maturity"], cf=float(r["cf"])))
    for k, v in (new or {}).items(): arch[k] = v
    if new:
        with open(BASKET_CSV, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["product", "expiry", "isin", "coupon", "maturity", "cf"])
            for (prod, e), bl in sorted(arch.items()):
                for b in bl: w.writerow([prod, e, b["isin"], b["coupon"], b["maturity"], b["cf"]])
        log(f"Eurex basket archive: {len(arch)} contracts")
    return dict(arch)


# ---------------------------------------------------------------- news
FEEDS = [("ECB", "https://www.ecb.europa.eu/rss/press.html"), ("ECB statistics", "https://www.ecb.europa.eu/rss/statpress.html"), ("ECB blog", "https://www.ecb.europa.eu/rss/blog.html"),
         ("Bundesbank", "https://www.bundesbank.de/service/rss/en/633306/feed.rss"), ("Banco de Espana", "https://www.bde.es/wbe/en/inicio/rss/rss-noticias/"),
         ("Belgian Debt Agency", "https://www.debtagency.be/en/rss.xml"), ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_monetary.xml")]


def update_news():
    path = DATA / "news.json"; old = json.load(open(path)) if path.exists() else {}
    items = {i["url"]: i for i in old.get("items", [])}
    for src, url in FEEDS:
        try: root = ET.fromstring(get(url).encode("utf-8"))
        except Exception as e: log(f"news {src}: failed {e}"); continue
        n = 0
        for it in root.iter("item"):
            link, title = (it.findtext("link") or "").strip(), (it.findtext("title") or "").strip()
            pd = it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or ""
            try: d = dt.datetime.strptime(pd.strip()[:25].strip(), "%a, %d %b %Y %H:%M:%S").date().isoformat()
            except ValueError: d = pd[:10] if re.match(r"\d{4}-\d{2}-\d{2}", pd) else None
            if link and title and d: items.setdefault(link, dict(date=d, source=src, title=title, url=link)); n += 1
        log(f"news {src}: {n} items in feed")
    keep = sorted(items.values(), key=lambda i: i["date"], reverse=True)[:400]
    old.update(items=keep, updated=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               note="Titles and links from the official feeds of the ECB (press, statistics, blog), the Bundesbank, the Banco de Espana, the Belgian Debt Agency and the Federal Reserve (monetary policy), read each day and archived (400 most recent). Press feeds are not included: their terms of use have not been read.")
    json.dump(old, open(path, "w"), ensure_ascii=False, indent=0)


# ---------------------------------------------------------------- build
def series(id_, group, country, tenor, name, data, decimals, source, keep=None, **kw):
    """decimals: what the page shows. keep: decimals stored, when the values are finer than what is shown."""
    ds = sorted(data)
    return dict(id=id_, group=group, country=country, tenor=tenor, name=name, unit="pct", decimals=decimals, source=source,
                dates=ds, values=[round(data[d], decimals if keep is None else keep) for d in ds], **kw)


def drop_spikes(name, data, bp=75):
    ds = sorted(data); bad = [b for a, b, c in zip(ds, ds[1:], ds[2:])
                             if (data[b] - data[a]) * (data[b] - data[c]) > 0 and min(abs(data[b] - data[a]), abs(data[b] - data[c])) * 100 >= bp]
    for d in bad: log(f"  {name}: {d} value {data[d]} dropped, isolated spike of {bp} bp or more against both neighbours")
    return {d: v for d, v in data.items() if d not in bad}


def drop_blips(name, data, ref, away=12, back=8):
    """Bad prints of a benchmark yield, seen through its spread to the German yield of the same source and time: a run of one or two days whose spread stands
    `away` bp or more on one side of both the day before and the day after, while those two days are within `back` bp of each other. A change of benchmark
    bond moves the spread and does not come back, so it is kept. Each value left out is logged; nothing is put in its place."""
    ds = sorted(d for d in data if d in ref); sp = [(data[d] - ref[d]) * 100 for d in ds]; bad, i = [], 1
    while i < len(sp) - 1:
        hit = False
        for run in (1, 2):
            j = i + run
            if j >= len(sp): break
            a, c, mid = sp[i - 1], sp[j], sp[i:j]
            if abs(a - c) <= back and (all(x >= max(a, c) + away for x in mid) or all(x <= min(a, c) - away for x in mid)):
                bad += ds[i:j]; log(f"  {name}: {', '.join(f'{d} value {data[d]}' for d in ds[i:j])} dropped, spread to the German yield of the same source at {', '.join(f'{x:.1f}' for x in mid)} bp between {a:.1f} and {c:.1f} bp")
                i = j; hit = True; break
        if not hit: i += 1
    return {d: v for d, v in data.items() if d not in bad}


def checks(name, data, max_jump):
    ds = sorted(data); jumps = [(b, round((data[b] - data[a]) * 100, 1)) for a, b in zip(ds, ds[1:]) if abs(data[b] - data[a]) * 100 > max_jump]
    log(f"  {name}: {len(ds)} days {ds[0] if ds else '-'} to {ds[-1] if ds else '-'}" + (f", day moves above {max_jump} bp: {jumps[:6]}" if jumps else ""))


def main():
    prev = json.load(open(DATA / "market.json"))
    prev_by = {s["id"]: s for s in prev["series"]}
    out, ok = [], {}

    def run(label, fn):
        try: r = fn(); ok[label] = True; return r
        except Exception as e: ok[label] = False; log(f"{label}: FAILED ({e}); previous values kept"); return None

    de = run("Germany (Bundesbank)", fetch_de)
    dp = run("Germany, curve parameters (Bundesbank)", fetch_de_params) if de else None
    if de and not dp and (RAW / "bbk_svensson.csv").exists():        # parameters of the earlier days from the archive: only the newest days stay on two decimals
        rows = [ln.strip().split(";") for ln in open(RAW / "bbk_svensson.csv") if ln[:1].isdigit()]
        dp = {r[0]: dict(zip(SV, map(float, r[1:]))) for r in rows if len(r) == 7}; log(f"  Germany: curve parameters read from the archive ({len(dp)} days)")
    fr = run("France (Banque de France TEC)", fetch_fr)
    es = run("Spain (Banco de Espana)", fetch_es)
    be = run("Belgium (National Bank of Belgium)", fetch_be)
    pt = run("Portugal (Banco de Portugal)", fetch_pt)
    it = run("Italy (Banca d'Italia)", fetch_it)
    nl = run("Netherlands (Riksbank)", fetch_nl)
    estr = run("ESTR (Bundesbank)", fetch_estr)
    mo = run("Monthly 10Y (Eurostat)", fetch_monthly)

    def add(id_, mk):
        if mk is not None: out.append(mk)
        elif id_ in prev_by: out.append(prev_by[id_])

    log("Checks:")
    # Germany, first: is the curve of each day a fair picture of the German bonds of that day? The prices of every bond and the curve parameters come from
    # the same publisher at the same time of day, so the yield the curve gives a bond can be set against its published yield (pipeline/bonds.py). On a usual
    # day the bonds stand 0.1 bp from the curve on average; a day on which they stand several basis points away, all on one side, is a day on which the
    # published curve went wrong (27 and 28 Aug and 1 Sep 2026: 9 bp). Such a day is left out of the German yields: nothing is put in its place.
    bstate, poor = None, set()
    if de and dp:
        import bonds
        try: bstate = bonds.curve_fit(bond_prices, dp, value_date, log, RAW); poor = bstate["poor"]
        except Exception as e:
            log(f"  German curve against its bonds: FAILED ({e!r}); the days judged by earlier runs are used")
            try: poor = bonds.poor_days(bonds.read_fit(RAW / bonds.FIT_FILE))
            except Exception: poor = set()
    # Germany: the published par yields have two decimals. The curve parameters of the same day give them back with four: a value is taken from the
    # parameters only when it rounds to the published figure, so the published figure stays the reference. Both are archived for the checks.
    de_pub = {t: dict(v) for t, v in (de or {}).items()}; fine = bool(de and dp); n_fine = n_all = 0; off_all = []
    if de and poor:
        gone = sorted(d for d in poor if d in de.get(10, {}))
        log(f"  Germany: {len(gone)} days left out of the curve, the published curve stands far from the bonds of the day: {gone[-12:]}")
    for t in DE_TENORS:
        if de and de.get(t):
            de[t] = {d: v for d, v in de[t].items() if d not in poor}
            de[t] = drop_spikes(f"DE {t}Y", de[t]); checks(f"DE {t}Y", de[t], 25)
            if fine:
                de[t], n, off = refine_de(de[t], dp, t); n_fine += n; n_all += len(de[t]); off_all += [(t,) + o for o in off]
        add(f"DE_{t}Y", series(f"DE_{t}Y", "yield", "DE", t, f"Germany {t}Y", de[t], 3 if fine else 2, "bbk_curve", keep=4 if fine else None,
                               kind="par yield, estimated curve") if de and de.get(t) else None)
    if fine:
        log(f"  Germany, par yields from the curve parameters: {n_fine} of {n_all} values refined to four decimals, {len(dp)} days of parameters"
            + (f"; {len(off_all)} recomputed values do not round to the published figure and keep it: {off_all[:6]}" if off_all else "; every recomputed value rounds to the published figure"))
        with open(RAW / "bbk_svensson.csv", "w") as f:
            f.write("# Deutsche Bundesbank, term structure of listed Federal securities: Svensson parameters of each day (BBSIS, item ZST)\ndate;" + ";".join(SV) + "\n")
            for day in sorted(dp): f.write(day + ";" + ";".join(repr(dp[day][k]) for k in SV) + "\n")
        with open(RAW / "bbk_par_published.csv", "w") as f:
            f.write("# Deutsche Bundesbank, par yields as published (two decimals), in %, by maturity in years\ndate;" + ";".join(str(t) for t in DE_TENORS) + "\n")
            for day in sorted({x for t in DE_TENORS for x in de_pub.get(t, {})}):
                f.write(day + ";" + ";".join("" if day not in de_pub.get(t, {}) else f"{de_pub[t][day]:.2f}" for t in DE_TENORS) + "\n")
    elif de: log("  Germany: curve parameters not read this time, the published two decimals are used")
    add("ESTR", series("ESTR", "mm", "EA", 0, "Euro short-term rate", estr, 3, "bbk_estr") if estr else None)
    for g in EZ:
        add(f"{g}_10Y_M", series(f"{g}_10Y_M", "yield_m", g, 10, f"{g} 10Y, monthly average", mo[g], 4, "eurostat_mcby") if mo and mo.get(g) else None)
    for t in sorted(ES_CODES.values()):
        if es and es.get(t): es[t] = drop_spikes(f"ES {t}Y", es[t]); checks(f"ES {t}Y", es[t], 30)
        add(f"ES_{t}Y", series(f"ES_{t}Y", "yield", "ES", t, f"Spain {t}Y", es[t], 2, "bde_yields", kind="yield from market trades") if es and es.get(t) else None)
    for t in BE_TENORS:
        if be and be.get(t): be[t] = drop_spikes(f"BE {t}Y", be[t]); checks(f"BE {t}Y", be[t], 30)
        add(f"BE_{t}Y", series(f"BE_{t}Y", "yield", "BE", t, f"Belgium {t}Y", be[t], 2, "nbb_olo", kind="average yield on OLOs at a fixed residual term") if be and be.get(t) else None)
    for t in (2, 3, 4, 5, 7, 10):
        if pt and pt.get(t): pt[t] = drop_spikes(f"PT {t}Y", pt[t]); checks(f"PT {t}Y", pt[t], 30)
        # The Portuguese yields are closing levels (measured on 1 Dec 2026: their daily changes move with the German benchmark yield of the Riksbank, correlation 0.82,
        # and not with the midday curve of the Bundesbank, 0.49). At 5 and 10 years the spread to Germany therefore uses that German yield (ref).
        add(f"PT_{t}Y", series(f"PT_{t}Y", "yield", "PT", t, f"Portugal {t}Y", pt[t], 2, "bdp_yields", kind="fixed-rate Treasury bonds at a residual maturity",
                               **({"ref": f"DE_{t}Y_RB"} if t in (5, 10) else {})) if pt and pt.get(t) else None)
    for t in IT_CODES.values():
        # Italian benchmark yields are shown exactly as Banca d'Italia publishes them (its terms: source cited, content unchanged), so no value is left out here.
        # They are taken during the day, not at the close (measured on 2 Dec 2026 over the 500 days to 30 Oct 2026: daily changes of the 10-year have a
        # correlation of 0.74 with the Bundesbank curve, 0.55 with the German close of the Riksbank and 0.28 with that close one day earlier): the spread
        # uses the Bundesbank curve, like France, Spain and Belgium.
        if it and it.get(t): checks(f"IT {t}Y", it[t], 40)
        add(f"IT_{t}Y", series(f"IT_{t}Y", "yield", "IT", t, f"Italy {t}Y", it[t], 3, "bdi_bmk", keep=5, kind="benchmark BTP, gross yield to maturity") if it and it.get(t) else None)
    for t in (5, 10):
        if nl:
            for c in ("NL", "DE"): nl[(c, t)] = drop_spikes(f"{c} {t}Y (Riksbank)", nl[(c, t)]); checks(f"{c} {t}Y (Riksbank)", nl[(c, t)], 30)
            nl[("NL", t)] = drop_blips(f"NL {t}Y (Riksbank)", nl[("NL", t)], nl[("DE", t)])
        add(f"NL_{t}Y", series(f"NL_{t}Y", "yield", "NL", t, f"Netherlands {t}Y", nl[("NL", t)], 3, "riksbank_nl", kind="benchmark government bond yield", ref=f"DE_{t}Y_RB") if nl else None)
        add(f"DE_{t}Y_RB", series(f"DE_{t}Y_RB", "ref", "DE", t, f"Germany {t}Y, benchmark yield (Riksbank)", nl[("DE", t)], 3, "riksbank_nl", kind="benchmark government bond yield") if nl else None)
    for t in FR_TENORS:
        if fr and fr.get(t): fr[t] = drop_spikes(f"FR {t}Y", fr[t]); checks(f"FR {t}Y", fr[t], 25)
        add(f"FR_{t}Y", series(f"FR_{t}Y", "yield", "FR", t, f"France {t}Y", fr[t], 3, "bdf_tec", kind="TEC constant-maturity index") if fr and fr.get(t) else None)

    last = max(s["dates"][-1] for s in out if s["group"] == "yield")
    FOOTER = "Daily data from public sources: central banks, debt agencies, Eurostat and Eurex. Every source, the status of its download and the methods are listed under Sources. No data point is invented or filled in: everything else is computed from the published values."
    now = dt.datetime.now(dt.timezone.utc)
    failed = [k for k, v in ok.items() if not v]
    status = f"Updated {now:%d %b %Y %H:%M} UTC." + (f" Not refreshed this time: {', '.join(failed)}." if failed else "")
    json.dump(dict(generated=now.isoformat(timespec="seconds"), private=False, status=status,
                   footer=FOOTER, series=out), open(DATA / "market.json", "w"), separators=(",", ":"))
    log(f"market.json: {len(out)} series, last daily date {last}")

    # ---- comparison with the double-read snapshot of 19 Nov 2026
    snap = json.load(open(DATA / "checks" / "snapshot_2026-11-19_market.json"))
    now_by = {s["id"]: dict(zip(s["dates"], s["values"])) for s in out}
    tot = bad = 0; ex = []
    for s in snap["series"]:
        cur = now_by.get(s["id"], {})
        for d, v in zip(s["dates"], s["values"]):
            if d in cur:
                tot += 1
                # German par yields are stored with four decimals from the curve parameters: the snapshot holds the published two decimals
                if abs(cur[d] - v) > (0.005 + 1e-9 if s["id"].startswith("DE_") and not s["id"].endswith("_RB") else 1e-9): bad += 1; ex.append((s["id"], d, v, cur[d]))
    log(f"Against the double-read snapshot of 19 Nov 2026: {tot} common values, {bad} differences {ex[:10]}")

    # ---- news
    try: update_news()
    except Exception as e: log(f"news: FAILED ({e})")

    # ---- auctions and calendar
    try:
        sys.path.insert(0, str(ROOT / 'pipeline')); import auctions; auctions.update(get, log)
    except Exception as e: log(f"auctions: FAILED ({e})")

    # ---- short-rate futures, download only: their overnight path finances the futures basis to the delivery day (the figures of the screen come further down)
    short = None
    try:
        import stir
        short = stir.fetch(get, log, RAW)
    except Exception as e: log(f"short-rate futures: download FAILED ({e!r})")

    # ---- futures
    fut = None
    try: fut = build_futures(now_by, short)
    except Exception as e: log(f"futures: FAILED ({e}); previous file kept")

    # ---- options on bond futures
    try:
        import options
        prev_o = json.load(open(DATA / "options.json")) if (DATA / "options.json").exists() else None
        o = options.build(get, log, RAW, prev_o, dv01=dv01_lookup(*fut) if fut else None)
        if o: options.write(o, DATA / "options.json")
    except Exception as e: log(f"options: FAILED ({e!r}); previous file kept")

    # ---- inflation-linked Federal bonds: real yields and breakevens
    try:
        import inflation
        prev_i = json.load(open(DATA / "inflation.json")) if (DATA / "inflation.json").exists() else None
        inf = inflation.build(get, log, bond_prices, value_date, prev_i)
        if inf: inflation.write(inf, DATA / "inflation.json")
    except Exception as e: log(f"inflation: FAILED ({e!r}); previous file kept")

    # ---- short-rate futures: ECB decisions priced, swap curve against the overnight rate, swap spreads
    try:
        import stir
        ev = json.load(open(DATA / "events.json")) if (DATA / "events.json").exists() else {}
        meetings = sorted(e["date"] for e in ev.get("events", []) if e.get("kind") == "ECB")
        yl = {(s["country"], s["tenor"]): dict(zip(s["dates"], s["values"])) for s in out if s["group"] == "yield" and s.get("tenor") in stir.TENORS}
        opt = json.load(open(DATA / "options.json")) if (DATA / "options.json").exists() else None
        prev_s = json.load(open(DATA / "stir.json")) if (DATA / "stir.json").exists() else None
        st = stir.build(get, log, RAW, meetings, ev.get("key_rates", []), yields=yl, sigma=schatz_vol(opt), prev=prev_s, fetched=short) if short else prev_s
        if st: stir.write(st, DATA / "stir.json")
    except Exception as e: log(f"short-rate futures: FAILED ({e!r}); previous file kept")

    # ---- treasury bills against the swap curve (Belgium, Spain): needs the money-market swap rates of the short-rate file
    try:
        import bills
        bl = bills.build(get, log, json.load(open(DATA / "stir.json")), RAW, es_text=ES_RAW.get("txt"))
        if bl: bills.write(bl, DATA / "bills.json")
    except Exception as e: log(f"bills against the swap curve: FAILED ({e!r}); previous file kept")
    # ---- Eurosystem holdings of public sector bonds (monthly files of the ECB)
    try:
        import eurosystem
        es = eurosystem.build(get, log, RAW)
        if es: eurosystem.write(es, DATA / "eurosystem.json")
    except Exception as e: log(f"Eurosystem holdings: FAILED ({e!r}); previous file kept")
    # ---- Finland, United States, United Kingdom, Japan: benchmark yields from the Riksbank, with two official comparisons
    try:
        import world
        wd = world.build(get, log, RAW, tec={t: now_by.get(f"FR_{t}Y") for t in (5, 10)})
        if wd: world.write(wd, DATA / "world.json")
    except Exception as e: log(f"other markets: FAILED ({e!r}); previous file kept")
    # ---- euro area yield curves of the ECB (AAA-rated issuers, all issuers), from the parameters the ECB publishes
    try:
        import eacurve
        ec = eacurve.build(get, log, germany={d: q for d, q in (dp or {}).items() if d not in poor} or None)
        if ec: eacurve.write(ec, DATA / "eacurve.json")
    except Exception as e: log(f"euro area curves: FAILED ({e!r}); previous file kept")
    # ---- German bonds one by one against the Bundesbank curve: the prices by ISIN and the curve parameters of the same day
    try:
        import bonds
        if not bstate: raise RuntimeError("the fit of the curve on its bonds was not computed in this run")
        fj = json.load(open(DATA / "futures.json")); ctd = {}
        for p in fj.get("products", []):
            for c in p.get("contracts", []):
                for b in c.get("basket", []):
                    if b.get("ctd") and b["isin"] not in ctd: ctd[b["isin"]] = f"{p['name'].replace('Euro-', '')} {c['label']}"
        bd = bonds.build(bstate, log, ctd=ctd)
        if bd: bonds.write(bd, DATA / "bonds.json")
    except Exception as e: log(f"German bonds against the curve: FAILED ({e!r}); previous file kept")
    (RAW / "update_log.txt").write_text(f"Run {now:%Y-%m-%d %H:%M} UTC\n" + "\n".join(LOG) + "\n")


def add_bdays(d, n):
    while n:
        d += dt.timedelta(days=1)
        if d.weekday() < 5: n -= 1
    return d


def delivery_day(expiry):
    d = dt.date(int(expiry[:4]), int(expiry[4:6]), 10)
    while d.weekday() > 4: d += dt.timedelta(days=1)
    return d


def value_date(busdate):
    """Value date of a bond bought on a futures business day: two business days later (weekends only)."""
    return add_bdays(dt.date.fromisoformat(busdate), 2)


def funding(estr, date):
    """Euro short-term rate that finances a bond on a business day: the rate of that day or, when it is not published, the latest earlier one.
    estr: {date: rate in %}. Returns (rate, date of the rate)."""
    d = date if date in estr else max((x for x in estr if x < date), default=None)
    if d is None: raise ValueError(f"no euro short-term rate on or before {date}")
    return estr[d], d


def basket_of(baskets, code, expiry):
    """Deliverable bonds of one contract, matched on product and delivery month."""
    return next((v for (p, e), v in baskets.items() if p == code and e.replace("-", "")[:6] == expiry[:6]), [])


def coupon_dates(maturity, vd, deliv):
    """Annual coupon schedule of a Federal bond around the delivery day: (coupon date in (vd, deliv] or None, last coupon date on or before deliv, the one after it)."""
    mat = dt.date.fromisoformat(maturity) if isinstance(maturity, str) else maturity; k = 0
    while _months_back(mat, 12 * (k + 1)) > deliv: k += 1          # mat - 12k months is the first coupon date after the delivery day
    nxt, prev = _months_back(mat, 12 * k), _months_back(mat, 12 * (k + 1))
    return (prev if vd < prev <= deliv else None), prev, nxt


def basket_basis(basket, prices, F, expiry, busdate, rate):
    """Basis of each deliverable bond of one contract on one business day. The formulas live here and nowhere else:
    the snapshot of the latest day and every point of the history are made by this function.
    basket: [{isin, coupon, maturity, cf}]; prices: {isin: {"KCP": clean price, "KDP": dirty price, "REN": yield}} of that day;
    F: settlement price of the future; rate: financing rate in % from the value date to the delivery day (simple, actual/360).
    For a bond with a price:
      gross basis   clean price - conversion factor x F
      implied repo  the rate r at which buying the bond, financing it and delivering it breaks even:
                    (P + AI)(1 + r d1/360) = F x CF + AI at delivery + C (1 + r d2/360), C being a coupon paid before delivery, d2 days before it
      net basis     gross basis - carry, carry = coupon income (actual/actual on the annual coupon periods) - cost of financing P + AI at `rate` (less C once it is paid)
    so the net basis is zero when the implied repo equals the financing rate. A bond without a price keeps its four basket columns.
    The cheapest to deliver (highest implied repo among the bonds priced) gets ctd=True.
    No figure when the value date is not before the delivery day (last trading day of a contract): the implied repo has no period."""
    vd, deliv = value_date(busdate), delivery_day(expiry); days = (deliv - vd).days
    rows = []
    for b in basket:
        row = dict(b); q = prices.get(b["isin"], {})
        if "KCP" in q and "KDP" in q and b["cf"] and days > 0:
            P, ai = q["KCP"], q["KDP"] - q["KCP"]; cd, prev, nxt = coupon_dates(b["maturity"], vd, deliv)
            # coupon income from the value date to the delivery day, actual/actual on the annual periods; the accrued interest of the value date is the source's own
            # (dirty minus clean price), so a bond in a long first coupon period is handled; an odd first coupon paid before delivery is not modelled
            if cd: income = b["coupon"] * ((cd - vd).days / (cd - _months_back(cd, 12)).days + (deliv - cd).days / (nxt - cd).days)
            else: income = b["coupon"] * days / (nxt - prev).days
            C = b["coupon"] if cd else 0.0; d2 = (deliv - cd).days if cd else 0; ai_del = ai + income - C
            row.update(price=P, accrued=round(ai, 4), gross_basis=round(P - b["cf"] * F, 4), **({"yield": q["REN"]} if "REN" in q else {}),
                       implied_repo=round((F * b["cf"] + ai_del + C - (P + ai)) / ((P + ai) * days / 360.0 - C * d2 / 360.0) * 100, 3))
            carry = income - ((P + ai) * days / 360.0 - C * d2 / 360.0) * rate / 100
            row["net_basis"] = round(row["gross_basis"] - carry, 4)
        rows.append(row)
    priced = [x for x in rows if "implied_repo" in x]
    if priced: max(priced, key=lambda x: x["implied_repo"])["ctd"] = True
    return rows


def term_funding(estr, short=None):
    """f(busdate, expiry) -> (financing rate in % from the value date to the delivery day, how, date of the fixing used).
    how = "path": the overnight path priced that day by the ECB dated futures, compounded to the delivery day (short = result of stir.fetch);
    how = "fixing": the euro short-term rate of the day (the latest earlier one when it is not published yet), when the path is not available."""
    def f(busdate, expiry):
        fix, fix_d = funding(estr, busdate)
        if short and busdate in short["by"]:
            import stir
            r = stir.term_rate(busdate, short["by"][busdate], short["fix"], value_date(busdate), delivery_day(expiry))
            if r is not None: return r, "path", fix_d
        return fix, "fixing", fix_d
    return f


def basis_history(settles, baskets, prices_by_isin, fund):
    """Cheapest to deliver and its basis on every archived settlement date of each contract. Pure: no download, no clock, no file.
    settles: {(product, expiry): {busdate: settlement price}}; baskets: {(product, expiry): [{isin, coupon, maturity, cf}]};
    prices_by_isin: {isin: {busdate: {"KCP": .., "KDP": .., "REN": ..}}}; fund: the function of term_funding.
    Nothing is filled in: a bond without a price on a date is left out on that date and `priced` says how many bonds had one;
    a date on which no bond has a price keeps its settlement price and gets null figures.
    Returns ({(product, expiry): {dates, settle, ctd, gross, net, irepo, priced, rate, basket}}, dates financed at the fixing for want of a path)."""
    out, flat = {}, set()
    for key, by_date in settles.items():
        bl = baskets.get(key) or []
        H = dict(dates=[], settle=[], ctd=[], gross=[], net=[], irepo=[], priced=[], rate=[], basket=len(bl))
        for d in sorted(by_date):
            rate, how, _ = fund(d, key[1])
            if how != "path": flat.add(d)
            day_px = {b["isin"]: prices_by_isin[b["isin"]][d] for b in bl if d in prices_by_isin.get(b["isin"], {})}
            rows = basket_basis(bl, day_px, by_date[d], key[1], d, rate)
            ctd = next((r for r in rows if r.get("ctd")), {})
            for k, v in (("dates", d), ("settle", by_date[d]), ("ctd", ctd.get("isin")), ("gross", ctd.get("gross_basis")), ("net", ctd.get("net_basis")),
                         ("irepo", ctd.get("implied_repo")), ("priced", sum("implied_repo" in r for r in rows)), ("rate", round(rate, 4))): H[k].append(v)
        out[key] = H
    return out, sorted(flat)


def _months_back(d, k):
    """The date k months before d, on the same day of the month (the last day of the month when it has none)."""
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12); m += 1; day = d.day
    while True:
        try: return dt.date(y, m, day)
        except ValueError: day -= 1


def coupons_per_year(isin):
    """Italian BTPs pay twice a year; Bunds, OATs, Spanish Bonos and European Union bonds once."""
    return 2 if isin.startswith("IT") else 1


def bond_yield(clean, coupon, maturity, settle, freq=1):
    """Yield to maturity of a fixed-rate bullet bond, in % with annual compounding, from its clean price on a settlement day.
    Regular coupons of coupon / freq on the anniversaries of the maturity date (and every 12 / freq months), accrued interest actual/actual
    within the coupon period, discounting at (1 + y) ** -(years to each payment) with the first period counted as its actual/actual fraction.
    For a bond paying twice a year this is the annual equivalent of the usual semi-annual yield. An odd first coupon is not modelled."""
    mat = dt.date.fromisoformat(maturity) if isinstance(maturity, str) else maturity
    if not settle < mat: return None
    step = 12 // freq; k = 0
    while _months_back(mat, (k + 1) * step) > settle: k += 1            # k regular periods lie wholly after the settlement day
    nxt, prev = _months_back(mat, k * step), _months_back(mat, (k + 1) * step)
    w = (nxt - settle).days / (nxt - prev).days; c = coupon / freq
    dirty = clean + c * (1 - w)
    def pv(y): return sum(c / (1 + y) ** ((w + j) / freq) for j in range(k + 1)) + 100 / (1 + y) ** ((w + k) / freq)
    lo, hi = -0.05, 0.50
    if not pv(hi) < dirty < pv(lo): return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if pv(mid) > dirty: lo = mid
        else: hi = mid
    return (lo + hi) / 2 * 100


def bond_clean(y, coupon, maturity, settle, freq=1):
    """Clean price of the bond at a yield in % with annual compounding: the pricing bond_yield inverts, same schedule and same day count."""
    mat = dt.date.fromisoformat(maturity) if isinstance(maturity, str) else maturity
    step = 12 // freq; k = 0
    while _months_back(mat, (k + 1) * step) > settle: k += 1
    nxt, prev = _months_back(mat, k * step), _months_back(mat, (k + 1) * step)
    w = (nxt - settle).days / (nxt - prev).days; c = coupon / freq; y = y / 100
    return sum(c / (1 + y) ** ((w + j) / freq) for j in range(k + 1)) + 100 / (1 + y) ** ((w + k) / freq) - c * (1 - w)


def future_dv01(y, bond, deliv):
    """Change of the futures price, in price points, for one basis point of forward yield of a deliverable bond:
    the central difference of its clean price on the delivery day at y - 1 bp and y + 1 bp, divided by its conversion factor."""
    f = coupons_per_year(bond["isin"])
    return (bond_clean(y - 0.01, bond["coupon"], bond["maturity"], deliv, f) - bond_clean(y + 0.01, bond["coupon"], bond["maturity"], deliv, f)) / 2 / bond["cf"]


def implied_history(by_date, basket, expiry):
    """Forward yield implied by a future, on each settlement date: at delivery a bond is invoiced at settlement price x conversion factor (plus accrued
    interest), so each deliverable bond has a yield at that clean price on the delivery day. The lowest of them is kept: the bond that carries it is the
    cheapest to deliver when the bonds of the basket trade at about the same yield, and for any other bond the figure is an upper bound of its forward yield.
    Returns {dates, yield (in %, 3 decimals), bond (ISIN), dv01}; a date on which no yield can be computed is left out.
    dv01 is the change of the futures price for one basis point of that forward yield (see future_dv01), 6 decimals."""
    deliv = delivery_day(expiry); H = dict(dates=[], bond=[]); H["yield"] = []; H["dv01"] = []; by = {b["isin"]: b for b in basket}
    for d in sorted(by_date):
        ys = [(bond_yield(by_date[d] * b["cf"], b["coupon"], b["maturity"], deliv, coupons_per_year(b["isin"])), b["isin"]) for b in basket if b["cf"]]
        ys = [x for x in ys if x[0] is not None]
        if not ys or dt.date.fromisoformat(d) >= deliv: continue
        y, isin = min(ys); H["dates"].append(d); H["yield"].append(round(y, 3)); H["bond"].append(isin); H["dv01"].append(round(future_dv01(y, by[isin], deliv), 6))
    return H


def schatz_vol(opt):
    """date -> yield volatility of the Schatz options in bp a year (nearest expiry with a figure), from data/options.json:
    the figure of that date, or the latest earlier one within ten days. None when unknown."""
    p = next((p for p in (opt or {}).get("products", []) if p["code"] == "OGBS"), None); by = {}
    for H in (p or {}).get("history", []):                 # sorted by expiry: the first hit of a date is its nearest expiry
        for d, v in zip(H["dates"], H["atm_bp"]):
            if v is not None and d not in by: by[d] = v
    days = sorted(by)
    def at(d):
        older = [x for x in days if x <= d]
        return by[older[-1]] if older and (dt.date.fromisoformat(d) - dt.date.fromisoformat(older[-1])).days <= 10 else None
    return at


def dv01_lookup(arch, baskets):
    """dv01(product, contract month yyyymm, date): the figure of implied_history for any archived contract, None when it cannot be computed.
    Used for the options: a volatility of the futures price becomes a volatility of the yield through this number."""
    cache = {}
    def f(code, month, date):
        e = next((k[2] for k in arch if k[1] == code and k[2].startswith(month)), None)
        if e is None: return None
        if (code, e) not in cache:
            bl = basket_of(baskets, code, e)
            try: cache[(code, e)] = implied_history({k[0]: float(r["settle"]) for k, r in arch.items() if k[1] == code and k[2] == e}, bl, e) if bl else None
            except Exception: cache[(code, e)] = None
        H = cache[(code, e)]
        return H["dv01"][H["dates"].index(date)] if H and date in H["dates"] else None
    return f


def bond_prices(isin, start, end):
    """Bundesbank reference prices of one German bond from start to end: {date: {"KCP": clean price, "KDP": dirty price, "REN": yield}}."""
    d = sdmx(json.loads(get(f"{BBK}/BBSSY/D.KCP+KDP+REN.EUR..{isin}.?format=sdmx_json&lang=en&startPeriod={start}&endPeriod={end}")))
    out = defaultdict(dict)
    for k, v in d.items():
        meas = next(x for x in k if x in ("KCP", "KDP", "REN"))
        for day, val in v.items(): out[day][meas] = val
    return dict(out)


def roll_history(arch, code, front, nxt):
    """Calendar roll of one product: on every archived date on which both contract months have a settlement price, the price of the front month
    minus the price of the next one, and the open interest and the volume of each month. Nothing is computed beyond that difference.
    arch: {(busdate, product, expiry): row of the settlement archive}; front, nxt: expiry dates (yyyymmdd, the last trading day of each month)."""
    R = dict(front=front, next=nxt, dates=[], spread=[], front_oi=[], next_oi=[], front_volume=[], next_volume=[])
    for d in sorted({k[0] for k in arch if k[1] == code}):
        a, b = arch.get((d, code, front)), arch.get((d, code, nxt))
        if not a or not b: continue
        R["dates"].append(d); R["spread"].append(round(float(a["settle"]) - float(b["settle"]), 3))
        for key, row, col in (("front_oi", a, "open_interest"), ("next_oi", b, "open_interest"), ("front_volume", a, "volume"), ("next_volume", b, "volume")): R[key].append(int(row[col]))
    return R


def write_futures(obj, path):
    """Same layout as before (indent=1), except that each array of a history stays on one line: a new day adds one value to it, not one line."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@history-array-{len(held) - 1}@@"
    flat = lambda c: dict(c, **{key: {k: hold(v) if isinstance(v, list) else v for k, v in c[key].items()} for key in ("history", "implied") if key in c})
    roll = lambda p: {"roll": {k: hold(v) if isinstance(v, list) else v for k, v in p["roll"].items()}} if "roll" in p else {}
    slim = dict(obj, products=[dict(p, contracts=[flat(c) for c in p["contracts"]], **roll(p)) for p in obj["products"]])
    txt = json.dumps(slim, indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@history-array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)


def build_futures(now_by, short=None):
    """short: the result of stir.fetch (archive of the short-rate futures and the ECB fixings), for the financing of the basis to the delivery day."""
    arch = eurex_archive()
    busdate = max(k[0] for k in arch)
    try: baskets = fetch_baskets()
    except Exception as e:
        log(f"Eurex baskets: FAILED ({e}); archived baskets used"); baskets = None
    baskets = basket_archive(baskets)
    prev = json.load(open(DATA / "futures.json"))
    if not baskets:  # previous baskets, without the price columns
        baskets = {(p["code"], c["expiry"]): [dict(isin=b["isin"], coupon=b["coupon"], maturity=b["maturity"], cf=b["cf"]) for b in c.get("basket", [])]
                   for p in prev["products"] for c in p["contracts"]}
    fund = term_funding(now_by["ESTR"], short)
    # The first two German contracts of each product get a basis: every archived settlement of theirs, and the Bundesbank reference prices of their deliverable bonds
    listed = {code: sorted({k[2] for k in arch if k[1] == code and k[0] == busdate})[:2] for code, *_ in PRODUCTS}
    series_of = lambda code, e: {k[0]: float(r["settle"]) for k, r in arch.items() if k[1] == code and k[2] == e}
    settles = {(code, e): series_of(code, e) for code, es in listed.items() if code.startswith("FGB") for e in es}
    first = min(min(v) for v in settles.values())
    isins = sorted({b["isin"] for k in settles for b in basket_of(baskets, *k) if b["isin"].startswith("DE")})
    px, px_hist, no_hist = {}, {}, None
    for isin in isins:
        s = None
        if not no_hist:         # one request per bond: every day since the first archived settlement
            try: s = bond_prices(isin, first, busdate)
            except Exception as e: no_hist = f"prices of {isin} since {first} not read ({e})"
        if s is None:           # the request used before the history existed, for the latest day only: the snapshot does not depend on the history
            try: s = bond_prices(isin, busdate, busdate)
            except Exception as e: log(f"  price {isin}: {e}"); continue
        px_hist[isin] = s
        if busdate in s: px[isin] = s[busdate]
        time.sleep(0.2)
    log(f"Bundesbank bond prices on {busdate}: {len(px)} of {len(isins)} German deliverable bonds")
    # ---- history of the basis: the same function as the snapshot below, on every archived settlement date. It never stops the run.
    hist = {}
    if not no_hist:
        try:
            hist, flat = basis_history(settles, {k: basket_of(baskets, *k) for k in settles}, px_hist, fund)
            n = sorted(len(v) for v in px_hist.values())
            log(f"Basis history since {first}: {n[0] if n else 0} to {n[-1] if n else 0} days of prices per bond; financed to the delivery day at the overnight path priced each day"
                + (f", except {len(flat)} dates financed at the fixing for want of ECB dated futures ({', '.join(flat[:6])}{' ...' if len(flat) > 6 else ''})" if flat else ""))
            for (code, e), H in hist.items():
                full = sum(k == H["basket"] and k > 0 for k in H["priced"]); none = sum(not k for k in H["priced"]); seq = [i for i in H["ctd"] if i]
                log(f"  {code} {e}: {len(H['dates'])} dates {H['dates'][0]} to {H['dates'][-1]}, all {H['basket']} bonds priced on {full}, part of the basket on {len(H['dates']) - full - none}, "
                    f"none on {none}, {sum(a != b for a, b in zip(seq, seq[1:]))} changes of cheapest to deliver")
        except Exception as e: hist, no_hist = {}, f"computation failed ({e!r})"
    if no_hist: log(f"Basis history: LEFT OUT of this run, {no_hist}. The page shows the latest settlement date only, as before.")
    products = []
    for code, pid, name, country, notional in PRODUCTS:
        exps = sorted({k[2] for k in arch if k[1] == code and k[0] == busdate})
        contracts = []
        for expiry in exps[:2]:
            r = arch[(busdate, code, expiry)]; F = float(r["settle"])
            bl = basket_of(baskets, code, expiry)
            rate, how, fix_d = fund(busdate, expiry)
            rows = basket_basis(bl, px if (code, expiry) in settles else {}, F, expiry, busdate, rate)
            for row in rows:        # forward yield of each bond at the invoice price of the day
                fy = bond_yield(F * row["cf"], row["coupon"], row["maturity"], delivery_day(expiry), coupons_per_year(row["isin"])) if row.get("cf") else None
                if fy is not None: row["fwd_yield"] = round(fy, 3)
            imp = {}
            try: imp = implied_history(series_of(code, expiry), bl, expiry) if bl else {}
            except Exception as e: log(f"  implied yield {code} {expiry}: LEFT OUT ({e!r})")
            contracts.append(dict(expiry=expiry, label=dt.date(int(expiry[:4]), int(expiry[4:6]), 1).strftime("%b %y"), delivery=delivery_day(expiry).isoformat(),
                                  settle=F, volume=int(r["volume"]), open_interest=int(r["open_interest"]), basket=rows,
                                  **({"funding": dict(rate=round(rate, 4), how=how, fixing_date=fix_d)} if (code, expiry) in settles else {}),
                                  **({"history": hist[(code, expiry)]} if (code, expiry) in hist else {}), **({"implied": imp} if imp.get("dates") else {})))
        roll = roll_history(arch, code, exps[0], exps[1]) if len(exps) > 1 else None
        products.append(dict(code=code, name=name, country=country, notional_coupon=notional, term=list(TERMS[code]), contracts=contracts, **({"roll": roll} if roll and roll["dates"] else {})))
    bd = dt.date.fromisoformat(busdate); bond_settle = value_date(busdate)
    note = ("Settlement prices and deliverable baskets: Eurex, shown with the written consent of Deutsche Boerse. "
            f"Basis, implied repo and cheapest-to-deliver are shown for the first two German contracts of each product. Bond prices are the Bundesbank reference prices of {bd:%d %b %Y}, "
            "set around midday in Frankfurt, while futures settle at 17:15 CET, so the basis is indicative. "
            f"Bond value date {bond_settle:%d %b %Y}, delivery on the 10th of the delivery month. "
            "Net basis finances the bond from the value date to the delivery day at the overnight rate the market prices over that period (the path of the ECB dated futures, compounded; "
            "the euro short-term rate of the day when that path is missing): a proxy for a term repo rate, which no free source gives. The rate used is shown with each basket. "
            "A coupon paid before delivery is counted, with its reinvestment; accrued interest is actual/actual. "
            "Implied repo is not shown in the last days before delivery: over a few days the gap between a midday bond price and a 17:15 settlement turns into tens of points of annual rate. "
            "No free price by bond is verified for the French, Italian, Spanish and European Union bonds: their baskets show conversion factors and the forward yield each bond "
            "would have at the invoice price (settlement price x conversion factor on the delivery day, annual compounding). "
            "A contract without open interest has a settlement price all the same: Eurex sets it, no trade made it.")
    # the contract month the page follows for futures-implied yields and spreads: the Bund contract with the larger open interest, for every product
    oi = lambda e: int(arch[(busdate, "FGBL", e)]["open_interest"])
    active = max(listed["FGBL"], key=oi)[:6] if listed.get("FGBL") else None
    log(f"Active contract month: {active} (Bund open interest " + ", ".join(f"{e[:6]} {oi(e):,}" for e in listed.get("FGBL", [])) + ")")
    write_futures(dict(asof=busdate, private=False, sources=["eurex", "bbk_prices"], active=active, note=note, products=products), DATA / "futures.json")
    log("futures.json: " + "; ".join(f"{p['code']} " + ", ".join(f"{c['label']} {c['settle']}" for c in p["contracts"]) for p in products))
    return arch, baskets


if __name__ == "__main__":
    main()
