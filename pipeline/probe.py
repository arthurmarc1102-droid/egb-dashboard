"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 12 of 2 Dec 2026: daily Italian yields. Banca d'Italia publishes the daily gross yields of the benchmark BTPs (table BMK0200 of its
statistical database). Its conditions for statistics allow free reuse with the source cited and the figures unchanged. The interactive site needs a
browser; this round tries the machine-to-machine export that Banca d'Italia registers with the IMF for its other tables
(a2a.bancaditalia.it/infostat/dataservices/export/...), on BMK0200 and BMK0100. Eurostat's daily series by country is tried again as a control."""
import datetime as dt, pathlib, re, time, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "egb-dashboard/1.0 (+https://github.com/arthurmarc1102-droid/egb-dashboard)"}
A = "https://a2a.bancaditalia.it/infostat/dataservices/export"
TRY = [
    ("bdi_ofs_control", f"{A}/EN/SDMXv21/DATA/CUBE/BANKITALIA/DIFF/OFS"),
    ("bdi_bmk0200_en", f"{A}/EN/SDMXv21/DATA/CUBE/BANKITALIA/DIFF/BMK0200"),
    ("bdi_bmk0200_it", f"{A}/IT/SDMXv21/DATA/CUBE/BANKITALIA/DIFF/BMK0200"),
    ("bdi_bmk0100_en", f"{A}/EN/SDMXv21/DATA/CUBE/BANKITALIA/DIFF/BMK0100"),
    ("bdi_bmk0200_csv", f"{A}/EN/CSV/DATA/CUBE/BANKITALIA/DIFF/BMK0200"),
    ("bdi_bmk0200_struct", f"{A}/EN/SDMXv21/STRUCTURE/CUBE/BANKITALIA/DIFF/BMK0200"),
    ("estat_mcby_d", "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/irt_lt_mcby_d?format=JSON&geo=IT&lastTimePeriod=5"),
]
out = [f"# Download test, round 12, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", "", "## Daily Italian yields: Banca d'Italia export service, Eurostat daily", ""]
for name, url in TRY:
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
            b = r.read(); st = r.status; ct = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        b = e.read() or b""; st = e.code; ct = e.headers.get("Content-Type", "") if e.headers else ""
    except Exception as e:
        out.append(f"- {name}: no answer ({e!r})"[:300]); continue
    txt = b.decode("utf-8", "replace")
    (raw / f"{name}.txt").write_text(txt[:400000])
    obs = len(re.findall(r"<(?:generic:)?Obs\b", txt)); series = len(re.findall(r"<(?:generic:)?Series\b", txt))
    periods = re.findall(r'TIME_PERIOD="([0-9-]+)"', txt) or re.findall(r"<(?:generic:)?ObsDimension value=\"([0-9-]+)\"", txt)
    span = f"{min(periods)} to {max(periods)}" if periods else "-"
    out.append(f"- {name}: HTTP {st}, {ct or '?'}, {len(b):,} bytes in {time.time() - t0:.1f} s; series {series}, observations {obs}, periods {span}")
    head = re.sub(r"\s+", " ", txt[:400]).replace("`", "'")
    out.append(f"  - start: `{head}`")
    keys = sorted(set(re.findall(r'<(?:generic:)?Value id="[A-Z_]+" value="([^"]+)"', txt)))[:60]
    if keys: out.append(f"  - dimension values seen: {', '.join(keys)}")
    time.sleep(1)
(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
