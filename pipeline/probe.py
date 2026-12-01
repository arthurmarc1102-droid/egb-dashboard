"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round of 1 Dec 2026, evening: short-rate futures on Eurex, ECB yield curves and euro short-term rate figures, Riksbank groups,
US Treasury curve, catalogues of the Bundesbank, the National Bank of Belgium and Banco de Portugal."""
import datetime as dt, json, pathlib, re, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
out = [f"# Download test, sources for short rates, euro area curves and more countries, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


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


# ---------------------------------------------------------------- 1. Eurex short-rate futures
out += ["## Eurex, short-rate futures (same address as the bond futures)", ""]
BUS = "20261130"
def eurex(t):
    js = json.loads(t); rows = js.get("dataRows", []); h = js.get("header", {})
    m = [r for r in rows if r.get("contractType") == "M"]
    keys = sorted(rows[0]) if rows else []
    first = "; ".join(f"{r.get('date')} settle {r.get('dSettle')} vol {r.get('volume')} OI {r.get('openInterest')}" for r in m[:14])
    return f"product header {str({k: v for k, v in h.items() if k != 'tradingDates'})[:300]}; {len(rows)} rows, {len(m)} monthly; keys {keys}; first: {first}; last expiry {m[-1].get('date') if m else None}"
for name, pid in (("FST3 three-month euro short-term rate futures", 3402480), ("FST3 other page id", 3402482), ("FEU3 three-month Euribor futures", 40828),
                  ("FEU3 other page id", 137458), ("FEMP ECB dated futures", 4853042)):
    test(f"{name} ({pid})", f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate={BUS}", eurex, save=f"eurex_stir_{pid}_{BUS}.json"); time.sleep(0.5)

# ---------------------------------------------------------------- 2. ECB data portal
out += ["", "## ECB data portal", ""]
E = "https://data-api.ecb.europa.eu/service/data/"
def csvhead(t, n=6):
    L = t.strip().splitlines(); return f"{len(L) - 1} rows; header {L[0][:240]}; " + " | ".join(x[:200] for x in L[1:n])
def series_list(t):
    L = t.strip().splitlines(); head = L[0].split(","); ki = head.index("KEY"); ti = head.index("TIME_PERIOD"); vi = head.index("OBS_VALUE")
    title = head.index("TITLE") if "TITLE" in head else None
    import csv, io
    rows = list(csv.reader(io.StringIO(t)))[1:]
    return f"{len(rows)} series; " + " | ".join(f"{r[ki]} {r[ti]} {r[vi]}" + (f" [{r[title][:60]}]" if title is not None else "") for r in rows[:400])
test("yield curve, 10-year par and spot, AAA and all issuers, last 3 days", E + "YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.PY_10Y+SR_10Y?lastNObservations=3&format=csvdata", csvhead, save="ecb_yc_10y.csv")
test("yield curve, every series of the all-issuers curve, last day", E + "YC/B.U2.EUR.4F.G_N_C.SV_C_YM.?lastNObservations=1&format=csvdata", lambda t: (lambda L: f"{len(L) - 1} series; data types " + " ".join(sorted({x.split(',')[0].split('.')[-1] for x in L[1:]})[:1200]))(t.strip().splitlines()), save="ecb_yc_all_types.csv", keep=400000)
test("yield curve, par yields 1 to 30 years, both curves, since 2026-11-01", E + "YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.PY_1Y+PY_2Y+PY_3Y+PY_5Y+PY_7Y+PY_10Y+PY_15Y+PY_20Y+PY_30Y?startPeriod=2026-11-01&format=csvdata", csvhead, save="ecb_yc_par_nov.csv")
test("euro short-term rate dataset, every series, last day", E + "EST/B..?lastNObservations=1&format=csvdata", series_list, save="ecb_est_all.csv")
test("financial market dataset, euro area benchmark yields, daily", E + "FM/D.U2.EUR.4F.BB..YLD?lastNObservations=2&format=csvdata", series_list, save="ecb_fm_bb.csv")
test("financial market dataset, every daily series of the euro area", E + "FM/D.U2.EUR...?lastNObservations=1&format=csvdata", series_list, save="ecb_fm_d_u2.csv", keep=400000)
test("key ECB interest rates (deposit facility), business frequency", E + "FM/B.U2.EUR.4F.KR.DFR.LEV?lastNObservations=3&format=csvdata", csvhead)

# ---------------------------------------------------------------- 3. Riksbank: whole groups in one call
out += ["", "## Riksbank, international government bonds by group", ""]
R = "https://api.riksbank.se/swea/v1/"
def rb(t):
    js = json.loads(t)
    if isinstance(js, list) and js and "seriesId" in js[0]:
        by = {}
        for o in js: by.setdefault(o["seriesId"], []).append((o.get("date"), o.get("value")))
        return f"{len(js)} observations, {len(by)} series: " + "; ".join(f"{k} {v[-1]} ({len(v)} obs from {v[0][0]})" for k, v in sorted(by.items()))
    return str(js)[:600]
for g in (99, 100):
    test(f"group {g}, by group, since 2026-11-01", f"{R}Observations/ByGroup/{g}/2026-11-01/2026-12-01", rb, save=f"riksbank_group_{g}.json"); time.sleep(13)
    test(f"group {g}, latest by group", f"{R}Observations/Latest/ByGroup/{g}", rb); time.sleep(13)
test("Finland 10-year, since 2015", f"{R}Observations/FIGVB10Y/2015-01-01/2026-12-01", lambda t: (lambda js: f"{len(js)} observations, {js[0]} to {js[-1]}")(json.loads(t)), save="riksbank_FIGVB10Y.json", keep=30000); time.sleep(13)
test("groups", f"{R}Groups", lambda t: t[:1500].replace("\n", " "))

# ---------------------------------------------------------------- 4. US Treasury daily par yield curve
out += ["", "## US Treasury, daily par yield curve", ""]
test("par yield curve, year 2026 (CSV)", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv",
     lambda t: (lambda L: f"{len(L) - 1} rows; {L[0][:200]} | {L[1][:200]} | {L[-1][:200]}")(t.strip().splitlines()), save="ust_par_2026.csv", keep=60000)

# ---------------------------------------------------------------- 5. catalogues
out += ["", "## Catalogues: what else the central banks publish", ""]
def flows(t):
    ids = re.findall(r'<(?:\w+:)?Dataflow[^>]*\bid="([^"]+)"[^>]*>\s*(?:<(?:\w+:)?Name[^>]*>([^<]*)</(?:\w+:)?Name>)?', t)
    hit = [f"{i} [{n[:70]}]" for i, n in ids if re.search(r"(?i)zins|rendite|yield|interest|swap|euribor|money market|geldmarkt|bond|anleihe|taux|rente|olo|irs", i + " " + n)]
    return f"{len(ids)} dataflows; matching: " + "; ".join(hit[:200])
test("Bundesbank, list of dataflows", "https://api.statistiken.bundesbank.de/rest/metadata/dataflow/BBK?lang=en", flows, save="bbk_dataflows.xml", keep=600000)
test("National Bank of Belgium, list of dataflows", "https://nsidisseminate-stat.nbb.be/rest/dataflow/all/all/latest", flows, save="nbb_dataflows.xml", keep=900000)
def bp(t):
    js = json.loads(t); res = js.get("results") or js.get("datasets") or js
    if isinstance(res, list): return f"{len(res)} entries: " + "; ".join(f"{(x.get('id') or '')[:12]} {x.get('label') or x.get('title') or ''}"[:110] for x in res[:80])
    return str(js)[:800]
test("Banco de Portugal, datasets of domain 26", "https://bpstat.bportugal.pt/data/v1/domains/26/datasets/?lang=EN&page_size=100", bp, save="bpstat_domain26.json", keep=300000)
test("Banco de Portugal, domains", "https://bpstat.bportugal.pt/data/v1/domains/?lang=EN&page_size=200", bp, save="bpstat_domains.json", keep=300000)
test("Banco de Espana, daily file used for Spain: its columns", "https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ead002.csv",
     lambda t: " | ".join(x[:900] for x in t.splitlines()[:6]), save="bde_ead002_head.csv", keep=20000)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:6000])
