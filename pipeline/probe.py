"""Download test (run 16): OeNB data service, Austrian government bond yields (hierarchy 24): positions and data format. Report in probe/report.md."""
import urllib.request, datetime, pathlib, re, time
UA = {"User-Agent": "egb-dashboard/1.0 (+https://github.com/arthurmarc1102-droid/egb-dashboard)"}
raw = pathlib.Path("probe/raw"); raw.mkdir(parents=True, exist_ok=True)
out = [f"# Download test, OeNB Austrian government bond yields, {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC\n"]
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r: return r.read()
B = "https://www.oenb.at/isadataservice/"
pos = []
try:
    b = get(B + "content?lang=EN&hierid=24"); t = b.decode("utf-8", "replace"); (raw / "oenb_content_24.xml").write_bytes(b)
    pos = re.findall(r'<position id="([^"]+)"\s*>\s*<text lang="EN">([^<]*)</text>', t)
    out.append(f"## positions of hierarchy 24: {len(pos)}"); out += [f"- {p}: {n}" for p, n in pos]
    out.append("  other tags: " + str(sorted(set(re.findall(r"<(\w+)", t)))))
except Exception as e: out.append(f"## content 24: FAILED {e}")
for p, n in pos[:12]:
    for extra in ("", "&freq=D", "&freq=D&starttime=2026-10-01", "&freq=M"):
        u = f"{B}data?lang=EN&hierid=24&pos={p}{extra}"
        try:
            b = get(u); t = b.decode("utf-8", "replace")
            if extra in ("", "&freq=D"): (raw / f"oenb_data_{p}{extra.replace('&', '_').replace('=', '')}.xml").write_bytes(b[:3_000_000])
            obs = re.findall(r'<obs[^>]*>', t)
            out.append(f"- OK {p}{extra}: {len(b)} bytes, {len(obs)} obs tags; head: {re.sub(chr(10), ' ', t[:900])}")
            out.append(f"    last obs tags: {obs[-3:]}")
        except Exception as e: out.append(f"- FAILED {p}{extra}: {e}")
        time.sleep(0.3)
(pathlib.Path("probe") / "report.md").write_text("\n".join(out) + "\n"); print("\n".join(out)[:12000])
