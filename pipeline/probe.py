"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 10 of 1 Dec 2026: why did every bond price request ending on 31 May 2022 fail in round 9? Six requests on one bond, with the exact answer of
the Bundesbank interface for each: the period asked, and the series asked together or one by one."""
import datetime as dt, json, pathlib, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
BBK = "https://api.statistiken.bundesbank.de/rest/data"
out = [f"# Download test, round 10, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", "", "## Bundesbank prices by bond: what the interface answers by period and by series", ""]


def test(title, url):
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r: b = r.read()
        js = json.loads(b); S = js["data"]["structure"]["dimensions"]["series"]; O = js["data"]["structure"]["dimensions"]["observation"][0]["values"]; rows = []
        for key, s in js["data"]["dataSets"][0]["series"].items():
            ids = [S[i]["values"][int(k)]["id"] for i, k in enumerate(key.split(":"))]; ds = sorted(O[int(i)]["id"] for i, v in s["observations"].items() if v and v[0] is not None)
            rows.append(f"{ids[1]}: {len(ds)} values {ds[0] if ds else ''} to {ds[-1] if ds else ''}")
        out.append(f"- OK {title}: {len(b)} bytes in {time.time() - t0:.1f} s; " + "; ".join(sorted(rows)))
    except urllib.error.HTTPError as e:
        out.append(f"- FAILED {title}: HTTP {e.code} {e.reason} in {time.time() - t0:.1f} s; body: {e.read()[:160]!r}")
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} in {time.time() - t0:.1f} s")
    time.sleep(1.0)


isin = "DE0001102341"          # Bund 2.50% 15 Aug 2046, issued in 2014
u = lambda keys, a, b: f"{BBK}/BBSSY/D.{keys}.EUR..{isin}.?format=sdmx_json&lang=en&startPeriod={a}&endPeriod={b}"
today = dt.date.today().isoformat()
test("three series, last three weeks (what the daily update asks)", u("KCP+KDP+REN", (dt.date.today() - dt.timedelta(days=21)).isoformat(), today))
test("three series, 2015 to today", u("KCP+KDP+REN", "2015-01-01", today))
test("three series, 2015 to 31 May 2022", u("KCP+KDP+REN", "2015-01-01", "2022-05-31"))
test("clean price and yield, 2015 to 31 May 2022", u("KCP+REN", "2015-01-01", "2022-05-31"))
test("clean price alone, 2015 to 31 May 2022", u("KCP", "2015-01-01", "2022-05-31"))
test("three series, 2021 only", u("KCP+KDP+REN", "2021-01-01", "2021-12-31"))
(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
