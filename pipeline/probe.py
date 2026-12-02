"""Download test run on GitHub (the working machine cannot reach the data hosts). Writes probe/report.md and samples under probe/raw/.
Round 13 of 2 Dec 2026: daily Italian yields, continued. Round 12 found that Banca d'Italia's export service answers its table BMK0200 (daily gross
yields of the benchmark BTPs) as a zipped CSV file, while the SDMX form of the same table is refused ("Risorsa Protetta"). This round keeps the
file as it comes (binary), opens it, and reports its columns, its series, their first and last dates, and the last values, in English and Italian."""
import csv, datetime as dt, io, pathlib, re, time, urllib.request, urllib.error, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]; raw = ROOT / "probe" / "raw"; raw.mkdir(parents=True, exist_ok=True)
for f in raw.glob("bdi_*.txt"): f.unlink()
UA = {"User-Agent": "egb-dashboard/1.0 (+https://github.com/arthurmarc1102-droid/egb-dashboard)"}
A = "https://a2a.bancaditalia.it/infostat/dataservices/export"
out = [f"# Download test, round 13, {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC", "", "## Banca d'Italia, table BMK0200 (and BMK0100) as CSV", ""]
for name, url in [("bmk0200_en", f"{A}/EN/CSV/DATA/CUBE/BANKITALIA/DIFF/BMK0200"), ("bmk0200_it", f"{A}/IT/CSV/DATA/CUBE/BANKITALIA/DIFF/BMK0200"),
                  ("bmk0100_en", f"{A}/EN/CSV/DATA/CUBE/BANKITALIA/DIFF/BMK0100")]:
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
            b = r.read(); hdr = dict(r.headers)
    except urllib.error.HTTPError as e:
        out.append(f"- {name}: HTTP {e.code}"); continue
    except Exception as e:
        out.append(f"- {name}: no answer ({e!r})"[:300]); continue
    out.append(f"- {name}: {len(b):,} bytes in {time.time() - t0:.1f} s; headers: " + "; ".join(f"{k}: {v}" for k, v in hdr.items() if k.lower() in ("content-type", "content-disposition", "last-modified", "etag", "cache-control", "date", "expires")))
    try: z = zipfile.ZipFile(io.BytesIO(b))
    except zipfile.BadZipFile:
        out.append(f"  - not a zip; start: `{b[:300]!r}`"); continue
    for info in z.infolist():
        data = z.read(info).decode("utf-8-sig", "replace")
        (raw / f"bdi_{name}__{info.filename}").write_text(data)
        lines = data.splitlines()
        out.append(f"  - file {info.filename}, {info.file_size:,} bytes, modified {dt.datetime(*info.date_time)}, {len(lines)} lines")
        for ln in lines[:12]: out.append(f"    - `{ln[:400]}`")
        # guess the layout: header row with dates or with series codes
        sep = ";" if lines and lines[0].count(";") > lines[0].count(",") else ","
        rows = list(csv.reader(io.StringIO(data), delimiter=sep))
        dates = [r[0] for r in rows if r and re.match(r"\d{4}-\d{2}-\d{2}$|\d{2}/\d{2}/\d{4}$", r[0].strip())]
        if dates: out.append(f"    - {len(dates)} rows starting with a date, first {dates[0]}, last {dates[-1]}")
        for ln in lines[-6:]: out.append(f"    - last: `{ln[:400]}`")
    time.sleep(1)
(ROOT / "probe" / "report.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
