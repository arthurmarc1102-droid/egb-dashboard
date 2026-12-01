"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 6 of 1 Dec 2026: the Svensson parameters of the Bundesbank term structure (to compute German par yields at full precision
instead of the published two decimals)."""
import datetime as dt, json, pathlib, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
BBK = "https://api.statistiken.bundesbank.de/rest/data"
out = [f"# Download test, round 6, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


def get(url, accept=None, timeout=90):
    req = urllib.request.Request(url, headers={**UA, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def series(t):
    """sdmx_json -> {tuple of dimension values: {date: value}}, with the names of the dimension values seen."""
    js = json.loads(t); S = js["data"]["structure"]["dimensions"]["series"]; O = js["data"]["structure"]["dimensions"]["observation"][0]["values"]; res = {}
    for key, s in js["data"]["dataSets"][0]["series"].items():
        ids = tuple(S[i]["values"][int(k)]["id"] for i, k in enumerate(key.split(":")))
        res[ids] = {O[int(i)]["id"]: v[0] for i, v in s["observations"].items() if v and v[0] is not None}
    names = {v["id"]: v.get("name", "") for d in S for v in d["values"]}
    return res, names


def test(title, url, save=None):
    try:
        t0 = time.time(); b = get(url); t = b.decode("utf-8", "replace"); res, names = series(t)
        if save: (raw / save).write_text(t)
        out.append(f"- OK {title}: {len(b)} bytes in {time.time() - t0:.1f} s, {len(res)} series")
        for ids, obs in sorted(res.items()):
            ds = sorted(obs); out.append(f"  - {'.'.join(ids)} | {names.get(ids[2], '')[:50]} / {names.get(ids[3], '')[:60]} / {names.get(ids[8], '')[:30]} | {len(ds)} obs {ds[0] if ds else ''} to {ds[-1] if ds else ''}, last {obs[ds[-1]] if ds else ''}")
        return res
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} ({url})"); return None


out += ["## Bundesbank BBSIS: what else the term-structure dataflow holds", ""]
tail = "EUR.S1311.B.A604"
test("item ZST, any valuation, no maturity (parameters?)", f"{BBK}/BBSIS/D.I.ZST..{tail}._Z.R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=300", save="bbk_bbsis_params.json")
time.sleep(1)
test("any item, any valuation, no maturity", f"{BBK}/BBSIS/D.I...{tail}._Z.R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=3")
time.sleep(1)
test("item ZST (spot rates?), valuation ZI, 1, 2, 5, 10, 30 years", f"{BBK}/BBSIS/D.I.ZST.ZI.{tail}.R01XX+R02XX+R05XX+R10XX+R30XX.R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=3")
time.sleep(1)
test("item ZAR (par yields), valuation ZI, 1, 2, 5, 10, 30 years", f"{BBK}/BBSIS/D.I.ZAR.ZI.{tail}.R01XX+R02XX+R05XX+R10XX+R30XX.R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=300", save="bbk_bbsis_par300.json")
time.sleep(1)
test("any item, any valuation, 10 years", f"{BBK}/BBSIS/D.I...{tail}.R10XX.R.A.A._Z._Z.A?format=sdmx_json&lang=en&lastNObservations=3")
time.sleep(1)
out += ["", "## Old database BBK01: parameters of the Svensson curve (WZ9801 to WZ9806)", ""]
for k in ("WZ9801", "WZ9802", "WZ9803", "WZ9804", "WZ9805", "WZ9806"):
    test(f"BBK01.{k}", f"{BBK}/BBK01/{k}?format=sdmx_json&lang=en&lastNObservations=3"); time.sleep(0.5)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:12000])
