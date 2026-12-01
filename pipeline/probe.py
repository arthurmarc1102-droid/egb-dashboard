"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 5 of 1 Dec 2026: ECB yield-curve parameters since 2015, US yields from the Federal Reserve, Riksbank group calls over a long range,
Spanish bills file, Bundesbank bill prices."""
import csv, datetime as dt, io, json, pathlib, re, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
out = [f"# Download test, round 5, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


def get(url, accept=None, timeout=90):
    req = urllib.request.Request(url, headers={**UA, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def test(title, url, fn, accept=None, save=None, keep=200000, cut=None):
    """cut: function text -> text kept in the sample (e.g. the tail of a long file)."""
    try:
        t0 = time.time(); b = get(url, accept); t = b.decode("utf-8", "replace")
        if save: (raw / save).write_text(cut(t) if cut else t[:keep])
        out.append(f"- OK {title}: {len(b)} bytes in {time.time() - t0:.1f} s. {fn(t)}")
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} ({url})")


def head(t, n=3, m=2, w=300):
    L = t.strip().splitlines(); return f"{len(L)} lines; " + " | ".join(x[:w] for x in L[:n]) + " ... " + " | ".join(x[:w] for x in L[-m:])


# ---------------------------------------------------------------- 1. ECB yield curves: the six parameters of each curve, every day since 2015
out += ["## ECB euro area yield curves: Svensson parameters, data only", ""]
PARAMS = "BETA0+BETA1+BETA2+BETA3+TAU1+TAU2"
def since(day): return lambda t: "\n".join([t.splitlines()[0]] + [l for l in t.splitlines()[1:] if l.rsplit(",", 2)[-2] >= day]) + "\n"
for name, code in (("AAA", "G_N_A"), ("all issuers", "G_N_C")):
    test(f"{name}, parameters since 2015", f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.{code}.SV_C_YM.{PARAMS}?format=csvdata&detail=dataonly&startPeriod=2015-01-01",
         lambda t: head(t, 2, 2, 200), accept="text/csv", save=f"ecb_yc_params_{code}.csv", cut=since("2025-06-01")); time.sleep(0.5)
test("published spot, par and forward rates, last 5 days, both curves (to check the formulas)",
     "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.SR_3M+SR_1Y+SR_2Y+SR_5Y+SR_10Y+SR_30Y+PY_2Y+PY_5Y+PY_10Y+PY_30Y+IF_1Y+IF_5Y+IF_10Y?format=csvdata&detail=dataonly&lastNObservations=5",
     lambda t: head(t, 2, 2, 200), accept="text/csv", save="ecb_yc_published.csv")
test("list of the data types of the dataset (which maturities exist)", "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.?format=csvdata&detail=serieskeysonly",
     lambda t: f"{len(t.splitlines()) - 1} series; " + " ".join(sorted({l.split(',')[0].split('.')[-1] for l in t.splitlines()[1:]}))[:3000], accept="text/csv", save="ecb_yc_keys.csv", keep=60000)

# ---------------------------------------------------------------- 2. United States: Federal Reserve H.15
out += ["", "## United States: Treasury constant maturities", ""]
test("Federal Reserve, H.15 package of Treasury constant maturities",
     "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78&lastobs=&from=01/01/2015&to=12/31/2026&filetype=csv&label=include&layout=seriescolumn",
     lambda t: head(t, 7, 2, 330), save="fed_h15.csv", cut=lambda t: "\n".join(t.splitlines()[:8] + t.splitlines()[-520:]) + "\n")
test("Federal Reserve, H.15 release page (links to the download)", "https://www.federalreserve.gov/releases/h15/",
     lambda t: " | ".join(sorted(set(re.findall(r'href="([^"]*(?:datadownload|\.csv|\.xml)[^"]*)"', t)))[:12]), save="fed_h15.html", keep=120000)
test("FRED graph export, DGS10 (the site's own download link)", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=2026-10-01", lambda t: head(t, 2, 2, 100), save="fred_dgs10.csv")
test("US Treasury, interest rate statistics page", "https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics",
     lambda t: " | ".join(sorted(set(re.findall(r'href="([^"]*(?:\.csv|xml\?data)[^"]*)"', t)))[:10]) or "no file link", save=None)

# ---------------------------------------------------------------- 3. Riksbank: the two groups of international yields over a long range
out += ["", "## Riksbank: international government bond yields by group, since 2015", ""]
def rb(t):
    js = json.loads(t); by = {}
    for r in js: by.setdefault(r["seriesId"], []).append((r["date"], r["value"]))
    return " | ".join(f"{k}: {len(v)} obs {v[0][0]} to {v[-1][0]} last {v[-1][1]}" for k, v in sorted(by.items()))
def rb_cut(t): return json.dumps([r for r in json.loads(t) if r["date"] >= "2025-06-01"], separators=(",", ":"))
for g in (99, 100):
    test(f"group {g}", f"https://api.riksbank.se/swea/v1/Observations/ByGroup/{g}/2015-01-01/{dt.date.today().isoformat()}", rb, save=f"riksbank_group_{g}_long.json", cut=rb_cut); time.sleep(1.5)

# ---------------------------------------------------------------- 4. Spain: the bills in the Banco de Espana file
out += ["", "## Banco de Espana: table 1.3, which columns are bills", ""]
def bde(t):
    L = t.splitlines(); return f"{len(L)} lines; " + " || ".join(x[:900] for x in L[:6]) + " ... " + L[-1][:500]
try:
    b = get("https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ead002.csv"); t = b.decode("latin-1")
    (raw / "bde_ead002_head_tail.csv").write_text("\n".join(t.splitlines()[:8] + t.splitlines()[-30:]) + "\n")
    out.append(f"- OK ead002.csv: {len(b)} bytes. {bde(t)}")
except Exception as e: out.append(f"- FAILED ead002.csv: {e!r}")

# ---------------------------------------------------------------- 5. Bundesbank: prices of Treasury discount paper (Bubills), by ISIN
out += ["", "## Bundesbank: daily prices and yields of Federal securities, series keys", ""]
def keys(t):
    js = json.loads(t); S = js["data"]["structure"]["dimensions"]["series"]; ser = js["data"]["dataSets"][0]["series"]
    pos = next(i for i, d in enumerate(S) if any(v["id"].startswith("DE0") for v in d["values"])); isins = sorted({S[pos]["values"][int(k.split(":")[pos])]["id"] for k in ser})
    return f"{len(ser)} series, {len(isins)} ISINs; dims {[d['id'] for d in S]}; bills (DE000BU0...): {[i for i in isins if i.startswith('DE000BU0')][:40]}"
test("BBSSY, yields (REN), series keys only", "https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR...?detail=serieskeysonly&format=sdmx_json&lang=en", keys, save="bbk_bbssy_keys.json", keep=900000)
test("BBSSY, one bill if any: last 5 days of every measure for DE000BU0E329 (guess)", "https://api.statistiken.bundesbank.de/rest/data/BBSSY/D..EUR..DE000BU0E329.?format=sdmx_json&lang=en&lastNObservations=5",
     lambda t: str(json.loads(t)["data"]["dataSets"][0]["series"])[:600], save=None)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:12000])
