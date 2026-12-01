"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 7 of 1 Dec 2026: does the ECB Data Portal publish daily benchmark government bond yields by country (dataset FM, financial market data)?
The site has no daily Italian or Austrian yield; the ECB interface is already used for the euro short-term rate and the euro area curves."""
import csv, datetime as dt, io, pathlib, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; egb-dashboard/1.0; +https://github.com/arthurmarc1102-droid/egb-dashboard)"}
ECB = "https://data-api.ecb.europa.eu/service/data"
out = [f"# Download test, round 7, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", ""]


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()


def test(title, url, save=None, show=60):
    """One call in csvdata format: the series keys found, with their titles, their span and their last value."""
    try:
        t0 = time.time(); b = get(url); t = b.decode("utf-8", "replace")
        if save: (raw / save).write_text(t)
        rows = list(csv.DictReader(io.StringIO(t))); by = {}
        for r in rows: by.setdefault(r.get("KEY", "?"), []).append(r)
        out.append(f"- OK {title}: {len(b)} bytes in {time.time() - t0:.1f} s, {len(by)} series, {len(rows)} rows")
        for k in sorted(by)[:show]:
            rs = sorted(by[k], key=lambda r: r.get("TIME_PERIOD", "")); last = rs[-1]
            out.append(f"  - {k} | {(last.get('TITLE') or last.get('TITLE_COMPL') or '')[:110]} | {len(rs)} obs {rs[0].get('TIME_PERIOD')} to {last.get('TIME_PERIOD')}, last {last.get('OBS_VALUE')}")
        if len(by) > show: out.append(f"  - ... and {len(by) - show} more")
        return by
    except Exception as e:
        out.append(f"- FAILED {title}: {e!r} ({url})"); return None


q = "?lastNObservations=2&format=csvdata"
out += ["## ECB dataset FM: benchmark government bond yields", ""]
test("euro area 10-year benchmark yield, business daily", f"{ECB}/FM/B.U2.EUR.4F.BB.U2_10Y.YLD{q}")
test("euro area 10-year benchmark yield, daily", f"{ECB}/FM/D.U2.EUR.4F.BB.U2_10Y.YLD{q}")
test("Italy 10-year, monthly, ECB provider", f"{ECB}/FM/M.IT.EUR.4F.BB.IT10YT_RR.YLD{q}")
test("every business-daily benchmark bond series, any country and provider", f"{ECB}/FM/B..EUR..BB..YLD{q}", save="ecb_fm_bb_daily.csv", show=120)
test("every daily benchmark bond series, any country and provider", f"{ECB}/FM/D..EUR..BB..YLD{q}", show=120)
test("Italy, any frequency, any provider, benchmark bonds", f"{ECB}/FM/.IT.EUR..BB..{q}", show=80)
test("Austria, any frequency, any provider, benchmark bonds", f"{ECB}/FM/.AT.EUR..BB..{q}", show=40)
test("Italy, business daily, any instrument", f"{ECB}/FM/B.IT....{q}", show=60)
test("Italy, daily, any instrument", f"{ECB}/FM/D.IT....{q}", show=60)
out += ["", "## ECB dataset IRS: long-term interest rate statistics (convergence criterion)", ""]
test("Italy, any frequency", f"{ECB}/IRS/.IT.L.L40.CI.0000.EUR.N.Z{q}", show=10)
test("daily, any country", f"{ECB}/IRS/D..L.L40.CI.0000.EUR.N.Z{q}", show=40)
out += ["", "## ECB dataset YC: is there a curve by country?", ""]
test("yield curve parameters, any area, 10-year spot rate", f"{ECB}/YC/B..EUR.4F.G_N_A.SV_C_YM.SR_10Y{q}", show=40)
(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
