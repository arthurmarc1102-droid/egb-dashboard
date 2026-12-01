"""Second implementation of every figure of data/options.json, used by pipeline/verify.py.
Nothing is shared with pipeline/options.py: the normal distribution comes from math.erfc, a put is priced through parity, the volatility is found by
Newton's method on vega inside a bracket, and the rules (out-of-the-money option, rounding band, interpolations) are written again from their description."""
import csv, datetime as dt, json, math, statistics

SQ2PI = math.sqrt(2 * math.pi)
def Phi(x): return 0.5 * math.erfc(-x / math.sqrt(2))
def d1(F, K, T, s): v = s * math.sqrt(T); return (math.log(F / K) + 0.5 * v * v) / v
def price(F, K, T, s, call):
    a = d1(F, K, T, s); c = F * Phi(a) - K * Phi(a - s * math.sqrt(T))
    return c if call else c - (F - K)                      # call - put = future - strike, nothing discounted
def vega(F, K, T, s): return F * math.exp(-d1(F, K, T, s) ** 2 / 2) / SQ2PI * math.sqrt(T)
def solve(F, K, T, target, call):
    if T <= 0 or target <= max((F - K) if call else (K - F), 0) + 1e-12 or price(F, K, T, 5.0, call) <= target: return None
    lo, hi = 1e-6, 5.0; s = min(4.0, max(0.005, SQ2PI / math.sqrt(T) * target / F))
    for _ in range(300):
        e = price(F, K, T, s, call) - target
        if abs(e) < 1e-14: break
        if e > 0: hi = s
        else: lo = s
        g = vega(F, K, T, s); n = s - e / g if g > 1e-14 else (lo + hi) / 2
        s = n if lo < n < hi else (lo + hi) / 2
        if hi - lo < 1e-15: break
    return s
def figures(K, C, P, F, tick, days, dv01, rel=0.03):
    """(vol by strike in %, call delta by strike, figures) from the strikes, the two settlement prices and the forward."""
    T = days / 365; vol, dl = [], []
    for k, c, p in zip(K, C, P):
        call = k >= F; px = c if call else p; v = solve(F, k, T, px, call)
        if v is not None:
            a, b = solve(F, k, T, px - tick / 2, call), solve(F, k, T, px + tick / 2, call)
            if a is None or b is None or (b - a) / 2 > rel * v: v = None
        vol.append(v); dl.append(None if v is None else Phi(d1(F, k, T, v)))
    ok = [i for i, v in enumerate(vol) if v is not None]; fig = dict(atm=None, c25=None, p25=None, rr25=None, bf25=None, straddle=None, atm_bp=None, atm_bpd=None, straddle_bp=None)
    below = [i for i in ok if K[i] <= F]; above = [i for i in ok if K[i] >= F]
    if below and above:
        i, j = below[-1], above[0]; fig["atm"] = vol[i] if i == j else vol[i] + (vol[j] - vol[i]) * (F - K[i]) / (K[j] - K[i])
    def wing(target):
        for i, j in zip(ok, ok[1:]):
            if dl[i] >= target >= dl[j] and dl[i] > dl[j]: return vol[i] + (vol[j] - vol[i]) * (dl[i] - target) / (dl[i] - dl[j])
    fig["c25"], fig["p25"] = wing(0.25), wing(0.75)
    if fig["c25"] is not None and fig["p25"] is not None:
        fig["rr25"] = fig["c25"] - fig["p25"]
        if fig["atm"] is not None: fig["bf25"] = (fig["c25"] + fig["p25"]) / 2 - fig["atm"]
    if fig["atm"] is not None:
        fig["straddle"] = 2 * price(F, F, T, fig["atm"], True)
        if dv01: fig["atm_bp"] = fig["atm"] * F / dv01; fig["atm_bpd"] = fig["atm_bp"] / math.sqrt(252); fig["straddle_bp"] = fig["straddle"] / dv01
    return vol, dl, fig

TOL = dict(atm=(100, 0.0011), c25=(100, 0.0011), p25=(100, 0.0011), rr25=(100, 0.0011), bf25=(100, 0.0011), straddle=(1, 0.00006), atm_bp=(1, 0.051), atm_bpd=(1, 0.0051), straddle_bp=(1, 0.051))
def run(D, FUT, FAIL, WARN, OK, today, bdays):
    path = D / "options.json"
    if not path.exists(): WARN.append("options: no file yet"); return
    O = json.load(open(path)); before = len(FAIL); nv = ns = nf = nh = npar = 0; worst = 0.0; worst_px = 0.0
    if not O.get("products"): WARN.append("options: the file holds no product (Eurex gave no option price at this update)"); return
    if bdays(dt.date.fromisoformat(O["asof"]), today) > 4: WARN.append(f"options: settlement date {O['asof']} is old")
    fut = {(p["code"], c["expiry"][:6]): c for p in FUT["products"] for c in p["contracts"]}
    for p in O["products"]:
        tick = p["tick"]
        if not p["expiries"]: FAIL.append(f"options {p['code']}: no expiry")
        for e in p["expiries"]:
            tag = f"options {p['code']} {e['expiry']}"; K, C, P = e["strikes"], e["call"], e["put"]; n = len(K)
            if n < 3 or K != sorted(set(K)) or any(len(e[x]) != n for x in ("call", "put", "vol", "delta", "call_oi", "put_oi", "call_volume", "put_volume")): FAIL.append(f"{tag}: strikes not sorted, or columns of different lengths"); continue
            days = (dt.date.fromisoformat(e["expiry"]) - dt.date.fromisoformat(p["asof"])).days
            if days != e["days"] or days <= 0: FAIL.append(f"{tag}: {e['days']} days in the file, {days} from the dates")
            if any(abs(x / tick - round(x / tick)) > 1e-6 for x in C + P): FAIL.append(f"{tag}: a settlement price that is not a multiple of the tick {tick}")
            F = statistics.median(k + c - q for k, c, q in zip(K, C, P))
            if abs(F - e["forward"]) > 1e-6: FAIL.append(f"{tag}: forward {e['forward']} in the file, {F:.4f} from call minus put")
            y, m = int(e["expiry"][:4]), int(e["expiry"][5:7]) + 1
            if m > 12: y, m = y + 1, 1
            q = min(x for x in (3, 6, 9, 12) if x >= m)
            if e["under"] != f"{y}{q:02d}": FAIL.append(f"{tag}: underlying future {e['under']} in the file, {y}{q:02d} by the rule of the contract")
            c = fut.get((p["future"], e["under"]))
            if c and FUT["asof"] == p["asof"]:               # the forward read from the options is the settlement price of the future
                npar += 1
                if abs(c["settle"] - F) > tick + 1e-9: FAIL.append(f"{tag}: forward {F:g} from the options, {c['settle']} for the {p['future']} {c['label']} future")
                H = c.get("implied") or {}
                if e["dv01"] is not None and H.get("dates") and H["dates"][-1] == p["asof"] and "dv01" in H and abs(H["dv01"][-1] - e["dv01"]) > 1e-9: FAIL.append(f"{tag}: dv01 {e['dv01']} differs from the one of the future {H['dv01'][-1]}")
            vol, dl, fig = figures(K, C, P, F, tick, days, e["dv01"])
            for i in range(n):
                a, b = e["vol"][i], vol[i]
                if (a is None) != (b is None): FAIL.append(f"{tag} strike {K[i]:g}: volatility {a} in the file, {b} by the second calculation"); continue
                if a is None: continue
                nv += 1; worst = max(worst, abs(a - b * 100))
                if abs(a - b * 100) > 0.0011: FAIL.append(f"{tag} strike {K[i]:g}: volatility {a} % in the file, {b * 100:.4f} % by the second calculation")
                if abs(e["delta"][i] - dl[i]) > 0.0011: FAIL.append(f"{tag} strike {K[i]:g}: delta {e['delta'][i]} in the file, {dl[i]:.4f} by the second calculation")
                back = price(F, K[i], days / 365, a / 100, K[i] >= F); px = C[i] if K[i] >= F else P[i]; worst_px = max(worst_px, abs(back - px) / tick)
                if abs(back - px) > 0.25 * tick: FAIL.append(f"{tag} strike {K[i]:g}: the volatility of the file gives {back:.4f}, the settlement price is {px}")
            for k, (mult, tol) in TOL.items():
                a, b = e.get(k), fig[k]; nf += 1
                if (a is None) != (b is None) or (a is not None and abs(a - b * mult) > tol): FAIL.append(f"{tag}: {k} {a} in the file, {None if b is None else round(b * mult, 4)} by the second calculation")
            if e["atm"] is not None and not 0.2 < e["atm"] < 40: FAIL.append(f"{tag}: at-the-money volatility {e['atm']} % out of range")
            ns += 1
    # history: every point again from the archived strikes, and the latest point of each expiry against the figures above
    arch = {}
    if (D / "raw" / "eurex_options.csv").exists():
        for r in csv.DictReader(open(D / "raw" / "eurex_options.csv")): arch.setdefault((r["product"], r["expiry"], r["busdate"]), []).append((float(r["strike"]), float(r["call"]), float(r["put"]), float(r["forward"])))
    for p in O["products"]:
        now = {e["expiry"]: e for e in p["expiries"]}
        for H in p.get("history", []):
            tag = f"options history {p['code']} {H['expiry']}"; ds = H["dates"]
            if not ds or ds != sorted(set(ds)) or any(len(H[x]) != len(ds) for x in ("forward", "atm", "rr25", "atm_bp")): FAIL.append(f"{tag}: dates not sorted, or columns of different lengths"); continue
            for i, d in enumerate(ds):
                rows = sorted(arch.get((p["code"], H["expiry"], d), []))
                if not rows: FAIL.append(f"{tag} {d}: no archived strike"); continue
                days = (dt.date.fromisoformat(H["expiry"]) - dt.date.fromisoformat(d)).days; F = rows[0][3]
                fig = figures([r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], F, p["tick"], days, None)[2]; nh += 1
                if abs(F - H["forward"][i]) > 1e-9 or fig["atm"] is None or abs(fig["atm"] * 100 - H["atm"][i]) > 0.0011 or (fig["rr25"] is None) != (H["rr25"][i] is None) or (fig["rr25"] is not None and abs(fig["rr25"] * 100 - H["rr25"][i]) > 0.0011):
                    FAIL.append(f"{tag} {d}: {H['atm'][i]} % and risk reversal {H['rr25'][i]} in the file, {None if fig['atm'] is None else round(fig['atm'] * 100, 4)} and {None if fig['rr25'] is None else round(fig['rr25'] * 100, 4)} from the archive")
            e = now.get(H["expiry"])
            if e and ds[-1] == p["asof"] and (H["atm"][-1], H["rr25"][-1], H["forward"][-1], H["atm_bp"][-1]) != (e["atm"], e["rr25"], e["forward"], e["atm_bp"]):
                FAIL.append(f"{tag}: last point {(H['atm'][-1], H['rr25'][-1], H['atm_bp'][-1])} differs from the figures of the day {(e['atm'], e['rr25'], e['atm_bp'])}")
    if len(FAIL) == before:
        OK.append(f"options: {ns} expiries of {len(O['products'])} products on {O['asof']}, {nv} volatilities within {worst:.4f} point of a second calculation and giving back the settlement price within {worst_px:.3f} tick, "
                  f"{nf} summary figures recomputed, forward equal to the futures settlement on {npar} expiries, {nh} history points recomputed from the archive")
