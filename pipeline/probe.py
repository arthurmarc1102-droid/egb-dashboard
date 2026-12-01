"""Download test (run 15): Riksbank Germany and Netherlands (same source for a spread), Bundesbank price history of the German deliverable bonds,
OeNB data service (Austria). Raw answers in probe/raw/, report in probe/report.md."""
import urllib.request, datetime, pathlib, json, re, csv, time
UA = {"User-Agent": "egb-dashboard/1.0 (+https://github.com/arthurmarc1102-droid/egb-dashboard)"}
raw = pathlib.Path("probe/raw"); raw.mkdir(parents=True, exist_ok=True)
out = [f"# Download test, Riksbank DE/NL, German deliverables, OeNB, {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC\n"]
def get(u, accept=None):
    h = dict(UA)
    if accept: h["Accept"] = accept
    with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=120) as r: return r.read()
def text(b): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", b.decode("utf-8", "replace"))))
today = datetime.date.today().isoformat()
# ---- (a) Riksbank
rb = {}
for sid in ("DEGVB5Y", "DEGVB10Y", "NLGVB5Y", "NLGVB10Y", "FRGVB10Y"):
    try:
        b = get(f"https://api.riksbank.se/swea/v1/Observations/{sid}/2015-01-01/{today}"); (raw / f"riksbank_{sid}.json").write_bytes(b)
        rb[sid] = {r["date"]: r["value"] for r in json.loads(b)}; ds = sorted(rb[sid])
        out.append(f"- Riksbank {sid}: {len(ds)} values, {ds[0]} to {ds[-1]}; last 6: " + ", ".join(f"{d} {rb[sid][d]}" for d in ds[-6:]))
    except Exception as e: out.append(f"- Riksbank {sid}: FAILED {e}")
    time.sleep(1.2)
for a, b_ in (("NLGVB10Y", "DEGVB10Y"), ("NLGVB5Y", "DEGVB5Y")):
    if a in rb and b_ in rb:
        only_a = sorted(set(rb[a]) - set(rb[b_])); only_b = sorted(set(rb[b_]) - set(rb[a]))
        out.append(f"  dates in {a} not in {b_}: {len(only_a)} (last {only_a[-5:]}); in {b_} not in {a}: {len(only_b)} (last {only_b[-5:]})")
# ---- (b) Bundesbank: prices of the German deliverable bonds since the first archived settlement
isins = {}
for r in csv.reader(open("data/raw/eurex_deliverables.csv"), delimiter=";"):
    if len(r) == 5 and r[0][:3] == "FGB" and r[1].startswith("DE"): isins.setdefault(r[1], []).append(r[0].split()[0] + " " + r[0].split()[2][:6])
out.append(f"\n## Bundesbank BBSSY, {len(isins)} German deliverable bonds since 2026-09-25")
for isin, where in sorted(isins.items()):
    try:
        b = get(f"https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.KCP+KDP+REN.EUR..{isin}.?format=sdmx_json&lang=en&startPeriod=2026-09-25&endPeriod={today}"); (raw / f"deliv_{isin}.json").write_bytes(b)
        js = json.loads(b); st = js["data"]["structure"]["dimensions"]; obs = st["observation"][0]["values"]; n = {}
        for key, s in js["data"]["dataSets"][0]["series"].items():
            ids = [st["series"][k]["values"][int(i)]["id"] for k, i in enumerate(key.split(":"))]; meas = next(x for x in ids if x in ("KCP", "KDP", "REN"))
            ds = sorted(obs[int(o)]["id"] for o, v in s["observations"].items() if v and v[0] is not None); n[meas] = f"{len(ds)} values {ds[0]} to {ds[-1]}" if ds else "none"
        out.append(f"- {isin} ({', '.join(where)}): {n}")
    except Exception as e: out.append(f"- {isin} ({', '.join(where)}): FAILED {e}")
    time.sleep(0.25)
# ---- (c) OeNB data service
out.append("\n## OeNB data service")
B = "https://www.oenb.at/isadataservice/"
for u in ("content?lang=EN", "content?lang=DE", "hierarchy?lang=EN", "content?lang=EN&hierid=11", "content?lang=EN&hierid=2", "content?lang=EN&hierid=22"):
    try:
        b = get(B + u); t = b.decode("utf-8", "replace"); (raw / ("oenb_" + re.sub(r"\W+", "_", u) + ".xml")).write_bytes(b[:2_000_000])
        out.append(f"- OK {u}: {len(b)} bytes; start: {t[:700]}")
        hits = sorted(set(re.findall(r"(?i)[^<>\n]{0,120}(?:yield|rendite|bond|anleihe)[^<>\n]{0,120}", t)))
        out.append(f"    lines about yields or bonds ({len(hits)}): " + " || ".join(hits[:40])[:6000])
    except Exception as e: out.append(f"- FAILED {u}: {e}")
out.append("\n## OeNB standard tables (isawebstat), titles by report number")
for rep in [f"2.{i}" for i in range(1, 21)] + [f"2.{i}.{j}" for i in (10, 11, 12, 13) for j in (1, 2, 3)]:
    try:
        b = get(f"https://www.oenb.at/isawebstat/stabfrage/createReport?lang=EN&original=false&report={rep}"); t = text(b); i = t.find("DATA - ")
        ttl = t[i:i + 150] if i >= 0 else t[:120]
        if "not available" not in t[:400]: out.append(f"- report {rep}: {ttl}")
        if re.search(r"(?i)yield|bond", ttl): out.append("    body: " + t[i:i + 1800]); (raw / f"oenb_report_{rep}.html").write_bytes(b)
    except Exception as e: out.append(f"- report {rep}: FAILED {e}")
    time.sleep(0.3)
(pathlib.Path("probe") / "report.md").write_text("\n".join(out) + "\n"); print("\n".join(out)[:15000])
