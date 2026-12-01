"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 3 of 1 Dec 2026: more Eurex bond futures (Italy 2 and 5 years, France 5 years, Spain, EU), ECB holdings files, Belgian bills history."""
import datetime as dt, json, pathlib, re, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
out = [f"# Download test, round 3: more bond futures, ECB holdings, Belgian bills, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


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


out += ["## Eurex bond futures: which statistics id answers", ""]
def eurex(t):
    js = json.loads(t); rows = js.get("dataRows", []); m = [r for r in rows if r.get("contractType") == "M"]
    return f"{len(m)} monthly rows: " + "; ".join(f"{r.get('date')} settle {r.get('dSettle')} vol {r.get('volume')} OI {r.get('openInt')}" for r in sorted(m, key=lambda r: r.get('date'))[:4])
for name, ids in (("FBTS short-term BTP", (42076, 137336)), ("FBTM mid-term BTP", (70008, 137350)), ("FBON Bono", (34690, 137424)),
                  ("FOAM mid-term OAT, candidates", (34686, 34688, 34682, 70010, 70012, 70014, 70018, 70006, 137402, 137408)), ("FBEU EU bond", (4663136, 4663138, 4663140))):
    for pid in ids:
        test(f"{name} ({pid})", f"https://www.eurex.com/api/v1/overallstatistics/{pid}?busdate=20261130", eurex, save=f"eurex_fut_{pid}.json"); time.sleep(0.4)
test("Euro-OAT futures page: links to the other product pages", "https://www.eurex.com/ex-en/markets/int/long-term-interest-rates/fix/government-bonds/Euro-OAT-Futures-34684",
     lambda t: " | ".join(sorted(set(re.findall(r'href="[^"]*/government-bonds/([A-Za-z-]+-\d+)"', t)))[:60]))

out += ["", "## ECB: holdings of the purchase programmes", ""]
def head(t): L = t.strip().splitlines(); return f"{len(L)} lines; " + " | ".join(x[:400] for x in L[:3]) + " ... " + " | ".join(x[:400] for x in L[-2:])
for f in ("PSPP_breakdown_history.csv", "PEPP_public_sector_securities_breakdown_history.csv", "APP_redemptions_history.csv", "APP_breakdown_history.csv"):
    test(f, "https://www.ecb.europa.eu/mopo/pdf/" + f, head, save="ecb_" + f, keep=400000)

out += ["", "## National Bank of Belgium: treasury certificates, daily since 2015", ""]
def nbb(t):
    import csv, io
    rows = list(csv.DictReader(io.StringIO(t))); by = {}
    for r in rows: by.setdefault((r["FREQ"], r["IRTRCERT_MATUR"], r.get("IRTRCERT_TYPE") or r.get("TYPE") or "?"), []).append((r["TIME_PERIOD"], r["OBS_VALUE"]))
    return f"{len(rows)} rows; columns {list(rows[0]) if rows else None}; " + " | ".join(f"{k}: {len(v)} obs {v[0][0]} to {v[-1][0]} last {v[-1][1]}" for k, v in sorted(by.items()) if k[0] == "D")
test("DF_IRTRCERT daily", "https://nsidisseminate-stat.nbb.be/rest/data/BE2,DF_IRTRCERT,1.0/D..?startPeriod=2015-01-01", nbb, accept="application/vnd.sdmx.data+csv;version=1.0.0", save="nbb_irtrcert_daily.csv", keep=900000)
test("DF_IRTRCERT structure (what A and L mean)", "https://nsidisseminate-stat.nbb.be/rest/dataflow/BE2/DF_IRTRCERT/1.0?references=all",
     lambda t: " | ".join(re.sub(r"\s+", " ", x)[:160] for x in re.findall(r'<structure:Code id="(?:A|L|1|2)"[^>]*>.*?</structure:Code>', t, re.S)[:12]), save="nbb_irtrcert_structure.xml", keep=300000)

out += ["", "## Bundesbank: financial market data (BBMF1), series keys", ""]
test("BBMF1, keys only", "https://api.statistiken.bundesbank.de/rest/data/BBMF1?detail=serieskeysonly&format=sdmx_json&lang=en",
     lambda t: (lambda js: f"{len(js['data']['dataSets'][0]['series'])} series; dims " + str([(d['id'], [v['id'] for v in d['values']][:25]) for d in js['data']['structure']['dimensions']['series']])[:2500])(json.loads(t)), save="bbk_bbmf1_keys.json", keep=400000)

(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out)[:8000])
