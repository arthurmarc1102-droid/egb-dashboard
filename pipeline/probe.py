"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 4 of 1 Dec 2026: settlement history of four more Eurex bond futures, official yields of the United States, the United Kingdom and Japan,
Finland, ECB liquidity files, more news feeds, list of the Riksbank series."""
import csv, datetime as dt, io, json, pathlib, re, time, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
out = [f"# Download test, round 4, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


def get(url, accept=None, timeout=60):
    req = urllib.request.Request(url, headers={**UA, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def test(title, url, fn, accept=None, save=None, keep=200000, binary=False):
    try:
        b = get(url, accept); t = b if binary else b.decode("utf-8", "replace")
        if save: (raw / save).write_bytes(b[:keep])
        out.append(f"- OK {title}: {len(b)} bytes. {fn(t)}")
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} ({url})")


def head(t, n=3, m=2, w=300):
    L = t.strip().splitlines(); return f"{len(L)} lines; " + " | ".join(x[:w] for x in L[:n]) + " ... " + " | ".join(x[:w] for x in L[-m:])


# ---------------------------------------------------------------- 1. Eurex: every offered day of four more bond futures
out += ["## Eurex: settlement history of the Italian short and mid, Spanish and EU bond futures", ""]
try:
    first = json.loads(get(f"https://www.eurex.com/api/v1/overallstatistics/34656?busdate={dt.date.today():%Y%m%d}"))
    days = sorted(dt.datetime.strptime(x[:10], "%d-%m-%Y").date().isoformat() for x in first["header"]["tradingDates"])
    rows, miss = [], []
    for code, pid in (("FBTS", 42076), ("FBTM", 70008), ("FBON", 34690), ("FBEU", 4663138)):
        for d in days:
            try: js = json.loads(get(f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate={d.replace('-', '')}"))
            except Exception as e: miss.append(f"{code} {d}: {e!r}"); continue
            for r in js.get("dataRows", []):
                if r.get("contractType") != "M" or not r.get("dSettle"): continue
                rows.append([d, code, r["date"], f"{round(r['dSettle'], 3 if code == 'FBTS' else 2)}", f"{int(r['volume'])}", f"{int(r['openInt'])}", repr(r["dSettle"])])
            time.sleep(0.15)
    with open(raw / "eurex_settle_new.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["busdate", "product", "expiry", "settle", "volume", "open_interest", "raw_settle"]); w.writerows(rows)
    out.append(f"- OK {len(days)} days offered ({days[0]} to {days[-1]}), {len(rows)} rows, {len(miss)} failed requests {miss[:3]}")
    for code in ("FBTS", "FBTM", "FBON", "FBEU"):
        mine = [r for r in rows if r[1] == code]; last = [r for r in mine if r[0] == days[-1]]
        out.append(f"  - {code}: {len(mine)} rows, {len({r[0] for r in mine})} days; last day " + "; ".join(f"{r[2]} {r[3]} vol {r[4]} OI {r[5]}" for r in last)
                   + f"; days with volume in the front month: {sum(1 for r in mine if int(r[4]) > 0 and r[2] == min(x[2] for x in mine if x[0] == r[0]))}"
                   + f"; settle values not on a 0.005 grid: {sum(1 for r in mine if abs(float(r[6]) * 200 - round(float(r[6]) * 200)) > 1e-6)}; not on a 0.01 grid: {sum(1 for r in mine if abs(float(r[6]) * 100 - round(float(r[6]) * 100)) > 1e-6)}")
except Exception as e:
    out.append(f"- FAILED Eurex history: {e!r}")

# ---------------------------------------------------------------- 2. United States: Treasury par yield curve
out += ["", "## US Treasury: daily par yield curve rates", ""]
for y in (2026, 2025):
    test(f"CSV {y}", f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv",
         lambda t: head(t, 3, 1, 260), save=f"ust_par_{y}.csv", keep=400000); time.sleep(0.5)
test("XML feed, November 2026", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=202611",
     lambda t: f"{t.count('<entry>')} entries; last: " + " ".join(re.findall(r"<d:(NEW_DATE|BC_2YEAR|BC_5YEAR|BC_10YEAR|BC_30YEAR)[^>]*>([^<]+)<", t)[-5:].__repr__().split()), save="ust_par_202611.xml", keep=400000)
test("real yield curve CSV 2026", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_real_yield_curve&field_tdr_date_value=2026&page&_format=csv",
     lambda t: head(t, 3, 1, 200), save="ust_real_2026.csv", keep=200000)

# ---------------------------------------------------------------- 3. United Kingdom: Bank of England
out += ["", "## Bank of England: gilt yields", ""]
test("database, nominal par yields 5, 10 and 20 years (IUDSNPY, IUDMNPY, IUDLNPY)",
     "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2015&Dateto=now&SeriesCodes=IUDSNPY,IUDMNPY,IUDLNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N",
     lambda t: head(t, 3, 2, 200), save="boe_par.csv", keep=400000)
test("database, zero-coupon 5 and 10 years (IUDSNZC, IUDMNZC)",
     "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2015&Dateto=now&SeriesCodes=IUDSNZC,IUDMNZC&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N",
     lambda t: head(t, 3, 2, 200), save="boe_zero.csv", keep=400000)
def boe_zip(b):
    z = zipfile.ZipFile(io.BytesIO(b)); return "files: " + " | ".join(f"{i.filename} ({i.file_size})" for i in z.infolist())
test("latest yield curve data (zip)", "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip", boe_zip, save="boe_latest_yield_curve.zip", keep=3000000, binary=True)

# ---------------------------------------------------------------- 4. Japan: Ministry of Finance
out += ["", "## Ministry of Finance Japan: JGB yields", ""]
test("current month", "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv", lambda t: head(t, 3, 2, 200), save="mof_jgbcme.csv")
test("all history", "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv", lambda t: head(t, 3, 2, 200), save="mof_jgbcme_all_tail.csv", keep=10**7)
try:    # keep only the tail of the long file
    p = raw / "mof_jgbcme_all_tail.csv"; L = p.read_text(errors="replace").splitlines(); p.write_text("\n".join(L[:3] + L[-700:]) + "\n")
except Exception as e: out.append(f"  (tail not cut: {e!r})")

# ---------------------------------------------------------------- 5. Finland, Ireland, Greece, Austria: anything daily and official
out += ["", "## Other euro area countries", ""]
def links(t): return " | ".join(sorted(set(re.findall(r'href="([^"]+\.(?:csv|xlsx?|json|zip)[^"]*)"', t)))[:25]) or "no file link; title " + "".join(re.findall(r"<title>(.*?)</title>", t, re.S)[:1]).strip()[:120]
for title, url, save in (
        ("Bank of Finland: benchmark bond yields page", "https://www.suomenpankki.fi/en/statistics/data-and-charts/interest-rates/tables/korot_taulukot/viitelainojen_korot_en/", "bof_bench.html"),
        ("Bank of Finland: interest rate charts", "https://www.suomenpankki.fi/en/statistics/data-and-charts/interest-rates/charts/korot_kuviot/valtioiden_viitelainojen_korot_pv_chrt_en/", "bof_chart.html"),
        ("State Treasury Finland: benchmark bonds", "https://www.treasuryfinland.fi/investor-relations/government-bonds/", "fi_treasury.html"),
        ("NTMA Ireland: government bonds", "https://www.ntma.ie/business-areas/funding-and-debt-management/government-securities/irish-government-bonds", "ntma_bonds.html"),
        ("Central Bank of Ireland: interest rate statistics", "https://www.centralbank.ie/statistics/data-and-analysis/retail-interest-rates", "cbi.html"),
        ("OeBFA Austria: government bonds", "https://www.oebfa.at/en/financing-instruments/government-bonds.html", "oebfa.html"),
        ("PDMA Greece", "https://www.pdma.gr/en/debt-instruments-greek-government-bonds/issuance-calendar-a-syndication-and-auction-results", "pdma.html"),
        ("IGCP Portugal: daily secondary market", "https://www.igcp.pt/en/menu-lateral/statistics/", "igcp.html")):
    test(title, url, links, save=save, keep=300000); time.sleep(0.4)

# ---------------------------------------------------------------- 6. ECB: liquidity
out += ["", "## ECB: daily liquidity, excess liquidity", ""]
test("liquidity page", "https://www.ecb.europa.eu/mopo/liq/html/index.en.html", links, save="ecb_liq.html", keep=400000)
test("history of liquidity conditions (csv, guessed name)", "https://www.ecb.europa.eu/stats/monetary/res/shared/data/hist_ecb_liq.csv", lambda t: head(t, 3, 1, 200), save="ecb_liq_hist.csv")
test("data portal, excess liquidity series ILM", "https://data-api.ecb.europa.eu/service/data/ILM/W.U2.C.L020200.U2.EUR?format=csvdata&lastNObservations=5", lambda t: head(t, 2, 2, 300), accept="text/csv", save="ecb_ilm.csv")
test("data portal, AAA curve, the Svensson parameters of the latest day", "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.BETA0+BETA1+BETA2+BETA3+TAU1+TAU2?format=csvdata&lastNObservations=2",
     lambda t: head(t, 2, 3, 300), accept="text/csv", save="ecb_yc_params.csv")
test("data portal, AAA and all issuers, par yields 1 to 30 years, since 2015 (size test)",
     "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.PY_1Y+PY_2Y+PY_3Y+PY_5Y+PY_7Y+PY_10Y+PY_15Y+PY_20Y+PY_30Y?format=csvdata&startPeriod=2015-01-01",
     lambda t: head(t, 2, 1, 260), accept="text/csv", save="ecb_yc_par_all.csv", keep=600000)
test("data portal, spot 2, 5, 10, 30 years and instantaneous forward 10 years, last 3 days",
     "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.SR_2Y+SR_5Y+SR_10Y+SR_30Y+IF_10Y?format=csvdata&lastNObservations=3",
     lambda t: head(t, 2, 3, 260), accept="text/csv", save="ecb_yc_spot.csv")

# ---------------------------------------------------------------- 7. Riksbank: what the interface offers
out += ["", "## Riksbank: groups and series on offer", ""]
def rb_groups(t):
    js = json.loads(t); flat = []
    def walk(g, depth=0):
        flat.append(f"{'>' * depth}{g.get('groupId')} {g.get('name')}")
        for c in g.get("childGroups") or []: walk(c, depth + 1)
    walk(js) if isinstance(js, dict) else [walk(g) for g in js]
    return " | ".join(flat)[:3500]
test("groups", "https://api.riksbank.se/swea/v1/Groups?language=en", rb_groups, save="riksbank_groups.json", keep=400000); time.sleep(1.2)
def rb_series(t):
    js = json.loads(t); eur = [s for s in js if re.search(r"EUR|EM|DE|FR|IT|ES|NL|FI|US|GB|JP", s.get("seriesId", ""))]
    return f"{len(js)} series; ids: " + " ".join(sorted(s["seriesId"] for s in js))[:6000]
test("series", "https://api.riksbank.se/swea/v1/Series?language=en", rb_series, save="riksbank_series.json", keep=900000)

# ---------------------------------------------------------------- 8. News feeds
out += ["", "## News feeds", ""]
def feed(t):
    items = re.findall(r"<(?:item|entry)\b.*?</(?:item|entry)>", t, re.S)
    def f(x, tag): m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", x, re.S); return re.sub(r"<!\[CDATA\[|\]\]>|\s+", " ", m.group(1)).strip()[:90] if m else ""
    return f"{len(items)} items; " + " || ".join(f"{f(x, 'pubDate') or f(x, 'updated') or f(x, 'dc:date')}: {f(x, 'title')}" for x in items[:3])
for title, url in (("ECB press", "https://www.ecb.europa.eu/rss/press.html"), ("ECB statistics press releases", "https://www.ecb.europa.eu/rss/statpress.html"),
                   ("ECB blog", "https://www.ecb.europa.eu/rss/blog.html"), ("ECB market operations", "https://www.ecb.europa.eu/rss/operations.html"),
                   ("Eurostat euro indicators", "https://ec.europa.eu/eurostat/api/dissemination/catalogue/rss/en/statistics-update.rss"),
                   ("Eurostat news releases", "https://ec.europa.eu/eurostat/en/search?p_p_id=estatsearchportlet_WAR_estatsearchportlet&p_p_lifecycle=2&p_p_resource_id=atom&_estatsearchportlet_WAR_estatsearchportlet_collection=CAT_EURNEW"),
                   ("Finanzagentur press", "https://www.deutsche-finanzagentur.de/en/rss.xml"), ("Finanzagentur press (2)", "https://www.deutsche-finanzagentur.de/en/press/press-releases/rss"),
                   ("Banque de France", "https://www.banque-france.fr/fr/rss.xml"), ("Banque de France (en)", "https://www.banque-france.fr/en/rss.xml"),
                   ("AFT", "https://www.aft.gouv.fr/fr/rss.xml"), ("AFT (en)", "https://www.aft.gouv.fr/en/rss.xml"),
                   ("MEF Dipartimento del Tesoro", "https://www.dt.mef.gov.it/it/rss/rss_news.xml"), ("MEF debito pubblico", "https://www.dt.mef.gov.it/rss/debito_pubblico.xml"),
                   ("Tesoro Publico", "https://www.tesoro.es/rss.xml"), ("DSTA", "https://english.dsta.nl/rss"), ("DSTA news", "https://english.dsta.nl/news/rss"),
                   ("Belgian Debt Agency", "https://www.debtagency.be/en/rss.xml"), ("OeBFA", "https://www.oebfa.at/en/rss.xml"), ("IGCP", "https://www.igcp.pt/en/rss"),
                   ("European Commission, EU as a borrower", "https://commission.europa.eu/node/5479/rss_en"), ("ESM", "https://www.esm.europa.eu/rss.xml"),
                   ("Federal Reserve press", "https://www.federalreserve.gov/feeds/press_all.xml"), ("Federal Reserve monetary policy", "https://www.federalreserve.gov/feeds/press_monetary.xml"),
                   ("Bank of England news", "https://www.bankofengland.co.uk/rss/news"), ("Bank of England publications", "https://www.bankofengland.co.uk/rss/publications"),
                   ("Banca d'Italia", "https://www.bancaditalia.it/util/index.rss.html?lingua=en"), ("Bank of Japan", "https://www.boj.or.jp/en/rss/whatsnew.xml"),
                   ("BIS central bank speeches", "https://www.bis.org/doclist/cbspeeches.rss"), ("Bundesbank", "https://www.bundesbank.de/service/rss/en/633306/feed.rss"),
                   ("Bundesbank press", "https://www.bundesbank.de/service/rss/en/633290/feed.rss"), ("Bundesbank speeches", "https://www.bundesbank.de/service/rss/en/633302/feed.rss")):
    test(title, url, feed, save=None); time.sleep(0.3)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:12000])
