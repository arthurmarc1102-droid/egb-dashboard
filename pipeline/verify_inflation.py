"""Checks of data/inflation.json, used by pipeline/verify.py. The yields are recomputed with the closed-form function of verify.py (a second
implementation of the bond maths), the breakevens and the index ratio from their definition, the annual rate of the price index from the index itself."""
import datetime as dt, json

def run(D, FAIL, WARN, OK, today, bdays, yield_check):
    path = D / "inflation.json"
    if not path.exists(): WARN.append("inflation: no file yet"); return
    I = json.load(open(path)); before = len(FAIL); worst = 0.0; n = 0
    if not I.get("bonds"): FAIL.append("inflation: no bond in the file"); return
    if bdays(dt.date.fromisoformat(I["asof"]), today) > 4: WARN.append(f"inflation: latest Bundesbank price dated {I['asof']}")
    def vdate(d):                                  # two business days after the price date
        d = dt.date.fromisoformat(d); k = 2
        while k: d += dt.timedelta(days=1); k -= d.weekday() < 5
        return d
    for b in I["bonds"]:
        tag = f"inflation {b['name']}"; R, B = b["real"], b["breakeven"]
        for name, S, cols in (("real yield", R, ("values",)), ("breakeven", B, ("values", "nominal"))):
            if not S["dates"] or S["dates"] != sorted(set(S["dates"])) or any(len(S[c]) != len(S["dates"]) for c in cols): FAIL.append(f"{tag}: {name} dates not sorted, or columns of different lengths")
        if len(FAIL) > before: continue
        if not all(-6 < v < 12 for v in R["values"]): FAIL.append(f"{tag}: a real yield out of range")
        if not all(-300 < v < 700 for v in B["values"]): FAIL.append(f"{tag}: a breakeven out of range")
        real = dict(zip(R["dates"], R["values"]))
        for d, be, nom in zip(B["dates"][-250:], B["values"][-250:], B["nominal"][-250:]):       # breakeven = nominal minus real, on the last 250 dates
            if d not in real or abs((nom - real[d]) * 100 - be) > 0.0051: FAIL.append(f"{tag} {d}: breakeven {be} bp, nominal {nom} minus real {real.get(d)}"); break
        d = R["dates"][-1]
        if d != b["asof"]: FAIL.append(f"{tag}: last real yield dated {d}, bond dated {b['asof']}")
        if b.get("price") is not None:          # the real yield again from the clean price, and the index ratio from the two prices
            y = yield_check(b["price"], b["coupon"], b["maturity"], vdate(d), 1); worst = max(worst, abs(y - R["values"][-1]) * 100); n += 1
            if abs(y - R["values"][-1]) > 0.02: FAIL.append(f"{tag}: real yield {R['values'][-1]} % in the file, {y:.4f} % from the clean price {b['price']}")
            m = dt.date.fromisoformat(b["maturity"]); vd = vdate(d); nxt = dt.date(vd.year, m.month, m.day)
            if nxt <= vd: nxt = dt.date(vd.year + 1, m.month, m.day)
            prev = dt.date(nxt.year - 1, m.month, m.day); ratio = b["dirty"] / (b["price"] + b["coupon"] * (vd - prev).days / (nxt - prev).days)
            if b.get("ratio") is None or abs(ratio - b["ratio"]) > 2e-5 or not 0.9 < ratio < 3: FAIL.append(f"{tag}: index ratio {b.get('ratio')} in the file, {ratio:.5f} from the two prices")
        gap = abs((dt.date.fromisoformat(b["maturity"]) - dt.date.fromisoformat(b["comp"]["maturity"])).days)
        if gap > 200: FAIL.append(f"{tag}: the nominal bond matures {gap} days away from the linker")
    H = I.get("hicp")
    if H:
        if H["dates"] != sorted(set(H["dates"])) or len(H["index"]) != len(H["dates"]) or len(H["yoy"]) != len(H["dates"]): FAIL.append("inflation, price index: dates not sorted, or columns of different lengths")
        else:
            idx = dict(zip(H["dates"], H["index"])); bad = 0; k = 0
            for d, r in zip(H["dates"], H["yoy"]):
                p = f"{int(d[:4]) - 1}{d[4:]}"
                if r is None or p not in idx: continue
                k += 1; bad += abs((idx[d] / idx[p] - 1) * 100 - r) > 0.11          # Eurostat rounds the rate to one decimal and the index to two
            if bad: FAIL.append(f"inflation, price index: {bad} of {k} annual rates differ from the change of the index over twelve months")
            age = (today.year - int(H["dates"][-1][:4])) * 12 + today.month - int(H["dates"][-1][5:7])
            if age > 3: WARN.append(f"inflation: price index stops in {H['dates'][-1][:7]}")
    else: WARN.append("inflation: no price index in the file")
    if len(FAIL) == before:
        OK.append(f"inflation: {len(I['bonds'])} linkers on {I['asof']}, real yields within {worst:.2f} bp of a second calculation from the clean price, breakevens equal to nominal minus real, index ratios recomputed"
                  + (f", annual rate of the price index consistent with the index on {k} months" if H else ""))
