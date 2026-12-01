"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 2 of 1 Dec 2026: ECB dated futures, Bundesbank real rates and short maturities, Belgian bills and reference loans,
Bank of Greece, ECB asset purchase programmes, longer history of the Eurex short-rate futures."""
import datetime as dt, json, pathlib, re, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
out = [f"# Download test, round 2: short rates, real rates, bills, Greece, ECB holdings, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


def get(url, accept=None, timeout=60):
    req = urllib.request.Request(url, headers={**UA, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def test(title, url, fn, accept=None, save=None, keep=200000):
    try:
        b = get(url, accept); t = b.decode("utf-8", "replace")
        if save: (raw / save).write_bytes(b[:keep])
        out.append(f"- OK {title}: {len(b)} bytes. {fn(t)}")
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} ({url})")


# ---------------------------------------------------------------- 1. Eurex: ECB dated futures, and how far back the short-rate futures go
out += ["## Eurex", ""]
def eurex(t):
    js = json.loads(t); rows = js.get("dataRows", []); m = [r for r in rows if r.get("contractType") == "M"]
    days = js.get("header", {}).get("tradingDates") or []
    return (f"{len(rows)} rows, {len(m)} monthly; trading dates {len(days)} from {days[0][:10] if days else None} to {days[-1][:10] if days else None}; "
            + "; ".join(f"{r.get('date')} settle {r.get('dSettle')} vol {r.get('volume')} OI {r.get('openInt')}" for r in sorted(m, key=lambda r: r.get('date'))[:40]))
for pid in (4853040, 4853044, 4853046, 4853038, 4853048, 4853050):
    test(f"ECB dated futures, candidate id {pid}", f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate=20261130", eurex, save=f"eurex_femp_{pid}.json"); time.sleep(0.4)
for name, pid in (("FST3", 3402482), ("FEU3", 40828)):
    test(f"{name} on 2026-11-30, all expiries sorted", f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate=20261130", eurex, save=f"eurex_{name}_20261130.json"); time.sleep(0.4)
    test(f"{name} on 2026-10-05 (history)", f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate=20261005", eurex, save=f"eurex_{name}_20261005.json"); time.sleep(0.4)
test("product search, 'ECB Dated'", "https://www.eurex.com/api/v1/products?search=ECB%20Dated", lambda t: t[:600].replace("\n", " "))
test("ECB dated futures, contract page (to find the statistics id)", "https://www.eurex.com/ex-en/markets/int/mon/3m-euro-str-futures/estr/ECB-Dated-Euro-STR-Futures-4853042",
     lambda t: "ids near 'overallstatistics' or productId: " + ", ".join(sorted(set(re.findall(r'(?:overallstatistics/|productId["\'=: ]+|product-id["\'=: ]+|data-product["\'=: ]+)(\d{4,9})', t)))[:30]) + " | numbers in data attributes: " + ", ".join(sorted(set(re.findall(r'data-[a-z-]+="(\d{5,9})"', t)))[:30]),
     save="eurex_femp_page.html", keep=400000)

# ---------------------------------------------------------------- 2. Bundesbank
out += ["", "## Bundesbank", ""]
B = "https://api.statistiken.bundesbank.de/rest/data/"
def sdmx_list(t, n=60):
    js = json.loads(t); st = js["data"]["structure"]; dims = st["dimensions"]["series"]; obs = st["dimensions"]["observation"][0]["values"]
    att = {a["id"]: a for a in (st.get("attributes") or {}).get("series", [])}
    ser = js["data"]["dataSets"][0]["series"]; rows = []
    for k, v in list(ser.items())[:n]:
        key = ".".join(dims[i]["values"][int(x)]["id"] for i, x in enumerate(k.split(":")))
        o = v["observations"]; last = max(o, key=int) if o else None
        title = ""
        if "BBK_TITLE_ENG" in att and v.get("attributes"):
            idx = [a["id"] for a in st["attributes"]["series"]].index("BBK_TITLE_ENG"); ai = v["attributes"][idx]
            title = (att["BBK_TITLE_ENG"]["values"][ai] or {}).get("name", "") if ai is not None else ""
        rows.append(f"{key} = {o[last][0] if last else None} on {obs[int(last)]['id'] if last else None} [{title[:90]}]")
    return f"{len(ser)} series: " + " | ".join(rows)
test("expected inflation and real interest rates (BBSEI), every series, last value", B + "BBSEI?format=sdmx_json&lang=en&lastNObservations=1", sdmx_list, save="bbk_bbsei.json", keep=400000)
test("term structure (BBSIS), daily par yields of listed Federal securities, every residual maturity, last value",
     B + "BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604..R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=1", lambda t: sdmx_list(t, 80), save="bbk_bbsis_par.json", keep=300000)
test("term structure (BBSIS), every daily series, last value", B + "BBSIS/D...........?format=sdmx_json&lang=en&lastNObservations=1", lambda t: sdmx_list(t, 140), save="bbk_bbsis_all.json", keep=900000)
test("central bank rates (BBIN1), every series, last value", B + "BBIN1?format=sdmx_json&lang=en&lastNObservations=1", lambda t: sdmx_list(t, 40), save="bbk_bbin1.json", keep=300000)

# ---------------------------------------------------------------- 3. National Bank of Belgium
out += ["", "## National Bank of Belgium", ""]
N = "https://nsidisseminate-stat.nbb.be/rest/data/BE2,"
CSV = "application/vnd.sdmx.data+csv;version=1.0.0"
def csvsum(t):
    import csv, io
    rows = list(csv.DictReader(io.StringIO(t)));
    if not rows: return "no row"
    keys = [k for k in rows[0] if k not in ("OBS_VALUE", "TIME_PERIOD", "DATAFLOW")]
    by = {}
    for r in rows: by.setdefault(tuple(r[k] for k in keys), []).append((r["TIME_PERIOD"], r["OBS_VALUE"]))
    return f"{len(rows)} rows, columns {list(rows[0])}; {len(by)} series: " + " | ".join(f"{'.'.join(k)} {v[-1]} ({len(v)} obs from {v[0][0]})" for k, v in list(by.items())[:40])
test("reference rates of treasury certificates (DF_IRTRCERT), since 2026-10-01", N + "DF_IRTRCERT,1.0/all?startPeriod=2026-10-01", csvsum, accept=CSV, save="nbb_irtrcert.csv")
test("long-term yield of the reference loans at 11am (DF_IROLOYLD), since 2026-10-01", N + "DF_IROLOYLD,1.0/all?startPeriod=2026-10-01", csvsum, accept=CSV, save="nbb_iroloyld.csv")
test("outstanding amount of linear bonds (DF_AMOLO), since 2026-06-01", N + "DF_AMOLO,1.0/all?startPeriod=2026-06-01", csvsum, accept=CSV, save="nbb_amolo.csv")

# ---------------------------------------------------------------- 4. Bank of Greece, ECB asset purchases: pages and the files they link to
out += ["", "## Bank of Greece and ECB pages: links to data files", ""]
def links(t):
    L = sorted(set(re.findall(r'href="([^"]+\.(?:xlsx?|csv|zip))"', t, re.I)))
    return f"{len(L)} file links: " + " | ".join(L[:60])
test("Bank of Greece, Greek government securities", "https://www.bankofgreece.gr/en/statistics/financial-markets-and-interest-rates/greek-government-securities", links, save="bog_ggs.html", keep=300000)
test("Bank of Greece, statistics on financial markets and interest rates", "https://www.bankofgreece.gr/en/statistics/financial-markets-and-interest-rates", lambda t: " | ".join(sorted(set(re.findall(r'href="(/en/statistics/financial-markets-and-interest-rates/[^"]+)"', t)))[:40]))
test("ECB, asset purchase programmes", "https://www.ecb.europa.eu/mopo/implement/app/html/index.en.html", links, save="ecb_app.html", keep=600000)
test("ECB, pandemic emergency purchase programme", "https://www.ecb.europa.eu/mopo/implement/pepp/html/index.en.html", links, save="ecb_pepp.html", keep=600000)
test("ECB, reserve maintenance periods calendar", "https://www.ecb.europa.eu/press/calendars/reserve/html/index.en.html", lambda t: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[t.find("<main"):]))[:2500], save="ecb_mp_calendar.html", keep=300000)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:8000])
