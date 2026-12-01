"""Checks of data/bills.json: every spread is formed again from the bill yield of the file and the money-market swap rate of data/stir.json,
and the Belgian yields are read again from the file of the National Bank kept under data/raw, with a reader of its own."""
import datetime as dt, json


def run(D, FAIL, WARN, OK, today, bdays):
    f = D / "bills.json"
    if not f.exists(): WARN.append("bills: no data file, the panel is hidden"); return
    B = json.load(open(f)); S = json.load(open(D / "stir.json")); H = B.get("history") or {}; ds = H.get("dates") or []
    if ds != (S.get("history") or {}).get("dates"): FAIL.append("the dates are not those of the swap curve"); return
    money = S["history"].get("money") or {}; n = 0
    for r in B.get("rows") or []:
        s = (H.get("series") or {}).get(r["id"]); m = str(r["months"])
        if not s or len(s["yld"]) != len(ds) or len(s["spread"]) != len(ds): FAIL.append(f"{r['id']}: no history, or columns of different lengths"); continue
        if H["ois"].get(m) != money.get(m): FAIL.append(f"{r['id']}: the swap rates of the file are not those of the short-rate file"); continue
        for d, y, sp, o in zip(ds, s["yld"], s["spread"], money[m]):
            want = None if y is None or o is None else round((y - o) * 100, 1)
            if want != sp: FAIL.append(f"{r['id']} {d}: spread {sp} in the file, {want} recomputed"); break
            if y is not None and not -1 < y < 10: FAIL.append(f"{r['id']} {d}: yield {y} %"); break
            n += sp is not None
        i = ds.index(r["date"]) if r["date"] in ds else -1
        if i < 0 or s["yld"][i] != r["yld"] or s["spread"][i] != r["spread"] or money[m][i] != r["ois"]: FAIL.append(f"{r['id']}: the row is not the history at {r['date']}")
        elif any(v is not None for v in s["spread"][i + 1:]): FAIL.append(f"{r['id']}: a later spread exists than the row shown")
        if abs(r["spread"]) > 150: WARN.append(f"bills {r['id']}: spread of {r['spread']} bp to the swap rate")
        if bdays(dt.date.fromisoformat(r["date"]), today) > 7: WARN.append(f"bills {r['id']}: last spread on {r['date']}")
    # second reading of the Belgian file: split on commas, columns found by name
    raw = D / "raw" / "nbb_treasury_certificates.csv"; k = 0
    if raw.exists():
        lines = raw.read_text().splitlines(); head = lines[0].split(","); ix = {c: head.index(c) for c in ("FREQ", "IRTRCERT_MATUR", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS")}; seen = {}
        for ln in lines[1:]:
            c = ln.split(",")
            if len(c) >= len(head) and c[ix["FREQ"]] == "D" and c[ix["OBS_STATUS"]] == "A" and c[ix["OBS_VALUE"]]: seen[(c[ix["IRTRCERT_MATUR"]], c[ix["TIME_PERIOD"]])] = float(c[ix["OBS_VALUE"]])
        for r in B.get("rows") or []:
            if r["country"] != "BE": continue
            v = seen.get((f"{r['months']}M", r["date"])); k += 1
            if v is None or abs(v - r["yld"]) > 1e-9: FAIL.append(f"{r['id']}: yield {r['yld']} in the file, {v} in the file of the National Bank of Belgium")
    if not B.get("rows"): FAIL.append("no row")
    if not FAIL:
        OK.append(f"bills against the swap curve to {B.get('asof')}: {len(B['rows'])} bills, {n} spreads formed again from the yields and the swap rates of the short-rate file"
                  + (f", {k} Belgian yields read again from the file of the National Bank" if k else "") + "; " + ", ".join(f"{r['id']} {r['spread']:+.1f} bp" for r in B["rows"]))
