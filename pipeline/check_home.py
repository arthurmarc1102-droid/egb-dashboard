"""Independent Python implementation of the brief (daily note, largest moves, z-scores, curve ladder),
written from the rules stated on the page, not from its code. Prints what the page should show, as JSON.
python3 pipeline/check_home.py data/market.json data/futures.json '{"countries": ["DE", "FR", "ES"], "win": 63, "label": "3M"}'"""
import datetime as dt, json, sys
from decimal import Decimal, ROUND_HALF_UP
import numpy as np

M = json.load(open(sys.argv[1])); F = json.load(open(sys.argv[2])); P = json.loads(sys.argv[3])
ORDER = ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT"]
NAME = dict(DE="Germany", FR="France", IT="Italy", ES="Spain", NL="Netherlands", BE="Belgium", AT="Austria", PT="Portugal")
BOND = dict(DE="Bunds", FR="OATs", IT="BTPs", ES="Bonos", NL="DSLs", BE="OLOs", AT="RAGBs", PT="PGBs")
SLOPES = [(2, 10), (5, 30), (2, 5), (5, 10), (10, 30), (2, 30)]; FLIES = [(2, 5, 10), (5, 10, 30), (2, 10, 30), (5, 7, 10), (10, 15, 30), (10, 20, 30)]
HEADLINE = [2, 5, 10, 30]; LADDER = [1, 2, 3, 5, 7, 10, 15, 20, 30]; MINUS, DASH = "−", "–"

# ---- number formats of the page: fixed decimals with halves rounded away from zero, a true minus sign
def fx(x, d): return str(Decimal(abs(float(x))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))
def num(x, d, sign=False):
    s = fx(x, d); zero = float(s) == 0
    return (MINUS if x < 0 and not zero else ("+" if sign and not zero else "")) + s
def bp(x): return num(x, 1, True)
def trim1(x): s = fx(x, 1); return s[:-2] if s.endswith(".0") else s
def bpw(x): return trim1(x) + " bp"
def lv(x): return (MINUS if x < 0 and float(fx(x, 1)) != 0 else "") + trim1(x)
def still(x): return abs(x) < 0.05
def short(iso): return dt.date.fromisoformat(iso).strftime("%d %b")

# ---- universe: yields, spreads to Germany, slopes, butterflies, boxes
Y = {}
for s in M["series"]:
    if s["group"] == "yield": Y.setdefault(s["country"], {})[s["tenor"]] = (dict(zip(s["dates"], s["values"])), s["decimals"])
X = {s["id"]: dict(zip(s["dates"], s["values"])) for s in M["series"] if s["group"] == "ref"}       # German yields of another source, named by a series as the German leg of its spread
REF_OF = {(s["country"], s["tenor"]): s["ref"] for s in M["series"] if s["group"] == "yield" and s.get("ref") in X}
def de(c, t): return X[REF_OF[(c, t)]] if (c, t) in REF_OF else Y["DE"][t][0] if t in Y["DE"] else None
def joined(maps, fn):
    ds = [d for d in sorted(maps[0]) if all(d in m for m in maps)]; return ds, [fn(*[m[d] for m in maps]) for d in ds]
U = []
def add(**k):
    if len(k["values"]) > 1: U.append(k)
y = lambda c, t: Y[c][t][0]
for c in ORDER:
    for t in sorted(Y.get(c, {})):
        ds = sorted(y(c, t)); add(id=f"{c}_{t}Y", name=f"{c} {t}Y", cat="outright", country=c, tenor=t, unit="pct", dec=Y[c][t][1], dates=ds, values=[y(c, t)[d] for d in ds])
for c in ORDER:
    if c != "DE":
        for t in sorted(Y.get(c, {})):
            if de(c, t) is not None: ds, v = joined([y(c, t), de(c, t)], lambda a, b: (a - b) * 100); add(id=f"{c}-DE_{t}Y", name=f"{c}{DASH}DE {t}Y", cat="spread", country=c, tenor=t, unit="bp", dates=ds, values=v)
for c in ORDER:
    for a, b in SLOPES:
        if a in Y.get(c, {}) and b in Y[c]: ds, v = joined([y(c, a), y(c, b)], lambda p, q: (q - p) * 100); add(id=f"{c}_{a}s{b}s", name=f"{c} {a}s{b}s", cat="slope", country=c, legs=f"{a}s{b}s", unit="bp", dates=ds, values=v)
for c in ORDER:
    for a, b, d in FLIES:
        if all(k in Y.get(c, {}) for k in (a, b, d)): ds, v = joined([y(c, a), y(c, b), y(c, d)], lambda p, q, r: (2 * q - p - r) * 100); add(id=f"{c}_{a}s{b}s{d}s", name=f"{c} {a}s{b}s{d}s", cat="fly", country=c, legs=f"{a}s{b}s{d}s", unit="bp", dates=ds, values=v)
for c in ORDER:
    if c != "DE":
        for a, b in SLOPES:
            if not all(k in Y.get(c, {}) for k in (a, b)): continue
            # the two German legs of a box come from one source: the country's own German yields when both maturities name one, else the German curve for both
            own = (c, a) in REF_OF and (c, b) in REF_OF; ga, gb = (de(c, a), de(c, b)) if own else (Y["DE"].get(a, (None,))[0], Y["DE"].get(b, (None,))[0])
            if ga is not None and gb is not None:
                ds, v = joined([y(c, a), y(c, b), ga, gb], lambda ca, cb, ra, rb: ((cb - ca) - (rb - ra)) * 100); add(id=f"{c}-DE_{a}s{b}s", name=f"{c}{DASH}DE {a}s{b}s box", cat="box", country=c, legs=f"{a}s{b}s", unit="bp", dates=ds, values=v)
# ---- forward yields implied by the bond futures and their spreads, for the contract month the data file names as active.
# Only a future with at least 10,000 contracts of open interest in that month gives structures; a spread needs both of its legs.
FUTY = (("FGBS", "DE", "Schatz", None), ("FGBM", "DE", "Bobl", None), ("FGBL", "DE", "Bund", None), ("FGBX", "DE", "Buxl", None), ("FOAT", "FR", "OAT", "FGBL"),
        ("FBTS", "IT", "Short BTP", "FGBS"), ("FBTM", "IT", "Mid BTP", "FGBM"), ("FBTP", "IT", "BTP", "FGBL"), ("FBON", "ES", "Bono", "FGBL"), ("FBEU", "EU", "EU bond", "FGBL"))
fby = {}
for code, c, nm, ref in FUTY:
    p = next((x for x in F.get("products", []) if x["code"] == code), None)
    k = next((x for x in p["contracts"] if F.get("active") and x["expiry"].startswith(F["active"]) and len(x.get("implied", {}).get("dates", [])) > 1), None) if p else None
    if k and k.get("open_interest", 0) >= 10000:
        fby[code] = (dict(zip(k["implied"]["dates"], k["implied"]["yield"])), c, nm, k["label"])
        add(id=f"FUT_{code}", name=f"{nm} fut", cat="futures", level=True, country=c, unit="pct", dec=3, dates=k["implied"]["dates"], values=k["implied"]["yield"])
for a, b in [(x[0], x[3]) for x in FUTY if x[3]] + [("FBTP", "FOAT"), ("FBTP", "FBTS"), ("FGBL", "FGBS")]:
    if a in fby and b in fby:
        ds, v = joined([fby[a][0], fby[b][0]], lambda x, y: (x - y) * 100)
        if len(v) > 1: add(id=f"FUT_{a}-{b}", name=f"{fby[a][2]}{DASH}{fby[b][2]} fut", cat="futures", country=fby[a][1], unit="bp", dates=ds, values=v, contract=fby[a][3])
# inflation-linked bonds, when their file exists next to the market file: a breakeven (and the difference of two) is a structure like any spread, a real yield is a level
import os
_ip = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "inflation.json")
if os.path.exists(_ip):
    _be = []
    for b in json.load(open(_ip)).get("bonds", []):
        yr = b["maturity"][:4]
        add(id=f"REAL_DE_{b['id']}", name=f"DE real {yr}", cat="inflation", level=True, country="DE", unit="pct", dec=3, dates=b["real"]["dates"], values=b["real"]["values"])
        U.append(dict(id=f"BE_DE_{b['id']}", name=f"DE breakeven {yr}", cat="inflation", country="DE", unit="bp", dates=b["breakeven"]["dates"], values=b["breakeven"]["values"])); _be.append((yr, U[-1]))
    for (ya, a), (yb, b) in zip(_be[1:], _be):
        ds, v = joined([dict(zip(a["dates"], a["values"])), dict(zip(b["dates"], b["values"]))], lambda p, q: p - q)
        add(id=f"{a['id']}-{yb}", name=f"DE breakeven {ya}{DASH}{yb}", cat="inflation", country="DE", unit="bp", dates=ds, values=v)
# swap spreads (government par yield minus the swap against the overnight rate), when the short-rate file exists: structures in bp like any spread
_sp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "stir.json")
if os.path.exists(_sp):
    _H = json.load(open(_sp)).get("history") or {}
    for k, arr in (_H.get("spreads") or {}).items():
        c, t = k.split("_"); pts = [(d, v) for d, v in zip(_H["dates"], arr) if v is not None]
        add(id=f"SS_{c}_{t}Y", name=f"{c} {t}Y to swap", cat="swap", country=c, unit="bp", dates=[d for d, _ in pts], values=[v for _, v in pts])
# treasury bills against the swap curve, when their file exists: one spread per bill, on the dates that have one
_bp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "bills.json")
if os.path.exists(_bp):
    _B = json.load(open(_bp)); _BH = _B.get("history") or {}
    for r in _B.get("rows", []):
        s = (_BH.get("series") or {}).get(r["id"])
        if not s: continue
        pts = [(d, v) for d, v in zip(_BH["dates"], s["spread"]) if v is not None]
        add(id=f"BILL_{r['id']}", name=f"{r['country']} {r['months']}M bill to swap", cat="swap", country=r["country"], unit="bp", dates=[d for d, _ in pts], values=[v for _, v in pts])
# euro area curves of the ECB, when their file exists: par yields of the two curves (levels), their slopes and the difference all issuers minus AAA
_ep = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "eacurve.json")
if os.path.exists(_ep):
    _E = json.load(open(_ep)); _by = {}; _nm = {"AAA": "AAA", "ALL": "all"}
    for c in _E.get("curves", []):
        _by[c["code"]] = {tn: dict(zip(c["dates"], c["par"][str(tn)])) for tn in (2, 5, 10, 30) if str(tn) in c["par"]}
        for tn, m in _by[c["code"]].items(): add(id=f"EA_{c['code']}_{tn}Y", name=f"EA {_nm[c['code']]} {tn}Y", cat="euro", level=True, country="EA", tenor=tn, unit="pct", dec=3, dates=c["dates"], values=c["par"][str(tn)])
        for fw in ("1Y1Y", "5Y5Y"):
            if fw in c["forward"]: add(id=f"EA_{c['code']}_{fw}", name=f"EA {_nm[c['code']]} {fw.lower()}", cat="euro", level=True, country="EA", unit="pct", dec=3, dates=c["dates"], values=c["forward"][fw])
        for a, b in ((2, 10), (10, 30)):
            if a in _by[c["code"]] and b in _by[c["code"]]:
                ds, v = joined([_by[c["code"]][a], _by[c["code"]][b]], lambda p, q: (q - p) * 100); add(id=f"EA_{c['code']}_{a}s{b}s", name=f"EA {_nm[c['code']]} {a}s{b}s", cat="euro", country="EA", legs=f"{a}s{b}s", unit="bp", dates=ds, values=v)
    if "AAA" in _by and "ALL" in _by:
        for tn in (2, 5, 10, 30):
            if tn in _by["AAA"] and tn in _by["ALL"]:
                ds, v = joined([_by["ALL"][tn], _by["AAA"][tn]], lambda p, q: (p - q) * 100); add(id=f"EA_ALL-AAA_{tn}Y", name=f"EA all{DASH}AAA {tn}Y", cat="euro", country="EA", tenor=tn, unit="bp", dates=ds, values=v)
# other markets (Finland, United States, United Kingdom, Japan), when their file exists: yields (levels) and spreads to the German yield of the same source.
# They are in the universe but not in the z-score ranking of the brief (category "world").
_wp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "world.json")
if os.path.exists(_wp):
    _W = json.load(open(_wp)); _refs = {r["id"]: dict(zip(r["dates"], r["values"])) for r in _W.get("refs", [])}
    for s in _W.get("series", []):
        sfx, cl = ("_RB", " close") if s["id"].endswith("_RB") else ("", "")          # a country that also has series in the main file (France)
        add(id=s["id"], name=f"{s['country']} {s['tenor']}Y{cl}", cat="world", level=True, country=s["country"], tenor=s["tenor"], unit="pct", dec=3, dates=s["dates"], values=s["values"])
        if s.get("ref") in _refs:
            ds, v = joined([dict(zip(s["dates"], s["values"])), _refs[s["ref"]]], lambda p, q: (p - q) * 100); add(id=f"{s['country']}-DE_{s['tenor']}Y{sfx}", name=f"{s['country']}{DASH}DE {s['tenor']}Y{cl}", cat="world", country=s["country"], tenor=s["tenor"], unit="bp", dates=ds, values=v)
BY = {u["id"]: u for u in U}
CLOSE = max(u["dates"][-1] for u in U if u["cat"] == "outright")
SEL = [c for c in P["countries"] if any(u["country"] == c and u["cat"] == "outright" for u in U)]
VIS = [u for u in U if u["country"] in P["countries"] or u["country"] in ("EA", "EU", "FI", "US", "GB", "JP")]     # items of these are shown whatever the countries selected
N, LABEL = P["win"], P["label"]

def change(u, k=1): return (u["values"][-1] - u["values"][-1 - k]) * (100 if u["unit"] == "pct" else 1)
def level(u): return num(u["values"][-1], u["dec"] if u["unit"] == "pct" else 1)
def stats(u):
    w = np.array(u["values"][-N:]); last = u["values"][-1]
    if len(w) < max(20, 0.9 * N): return None
    sd = w.std(ddof=1)
    return dict(last=last, z=(last - w.mean()) / sd if sd > 0 else float("nan"), pct=100 * ((w < last).sum() + 0.5 * (w == last).sum()) / len(w))

# ---- the daily note
def close_sentence(c):
    b, a, sl = BY.get(f"{c}_10Y"), BY.get(f"{c}_2Y"), BY.get(f"{c}_2s10s")
    d10 = change(b)
    ten = f"the 10-year yield was unchanged at {level(b)} %" if still(d10) else f"the 10-year yield {'fell' if d10 < 0 else 'rose'} {bpw(d10)} to {level(b)} %"
    late = f" Data to {short(b['dates'][-1])}." if b["dates"][-1] < CLOSE else ""
    if not a or not sl or a["dates"][-1] != b["dates"][-1]: return f"{BOND[c]}{'' if still(d10) else ' rallied' if d10 < 0 else ' sold off'}: {ten}.{late}"
    d2, ds = change(a), change(sl); mid = (d2 + d10) / 2; shape = "" if still(ds) else "steepened" if ds > 0 else "flattened"
    if still(d2) and still(d10): verb = ""
    elif d2 * d10 < 0 and abs(d2) >= 0.95 and abs(d10) >= 0.95: verb = "twist-" + shape
    elif not shape: verb = ("rallied" if mid < 0 else "sold off") + " in a parallel move"
    else: verb = shape if still(mid) else ("bull-" if mid < 0 else "bear-") + shape
    return f"{BOND[c]}{' ' + verb if verb else ''}: {ten}, 2s10s {'unchanged' if still(ds) else bpw(ds) + (' steeper' if ds > 0 else ' flatter')} at {lv(sl['values'][-1])} bp.{late}"
def spread_unit(c): return BY.get(f"{c}-DE_10Y") or next((x for x in U if x["cat"] == "spread" and x["country"] == c), None)
def fut_unit(c): return next((x for x in U if x["cat"] == "futures" and not x.get("level") and x["country"] == c and x["id"].endswith("-FGBL")), None)
def spread_sentence(c):
    u = spread_unit(c)
    if not u: return None
    st, d = stats(u), change(u)
    return (f"{u['tenor']}-year spread to Germany {lv(u['values'][-1])} bp, {'unchanged' if still(d) else bpw(d) + (' wider' if d > 0 else ' tighter')}"
            + (f", {LABEL} z-score {num(st['z'], 2, True)}" if st and st["z"] == st["z"] else "") + (f". Data to {short(u['dates'][-1])}." if u["dates"][-1] < CLOSE else "."))
def fut_sentence(c):
    u = fut_unit(c)
    if not u: return None
    st, d = stats(u), change(u)
    return (f"futures-implied spread to Germany {lv(u['values'][-1])} bp on the {u['contract']} contracts, {'unchanged' if still(d) else bpw(d) + (' wider' if d > 0 else ' tighter')}"
            + (f", {LABEL} z-score {num(st['z'], 2, True)}" if st and st["z"] == st["z"] else "") + (f". Settlement of {short(u['dates'][-1])}." if u["dates"][-1] != CLOSE else "."))
def shape_sentence(c):
    s = BY.get(f"{c}_5s30s") or BY.get(f"{c}_10s30s"); f = BY.get(f"{c}_2s5s10s") or next((x for x in U if x["cat"] == "fly" and x["country"] == c), None); parts = []
    if s: d = change(s); parts.append(f"{s['legs']} {lv(s['values'][-1])} bp, {'unchanged' if still(d) else bpw(d) + (' steeper' if d > 0 else ' flatter')}")
    if f: d = change(f); parts.append(f"{f['legs']} fly {lv(f['values'][-1])} bp, {'unchanged' if still(d) else 'belly ' + bpw(d) + (' cheaper' if d > 0 else ' richer')}")
    return f"{NAME[c]} {'; '.join(parts)}." if parts else None
def ranked_z():
    r = [(u, stats(u)) for u in VIS if u["cat"] not in ("outright", "world") and not u.get("level")]; r = [(u, s) for u, s in r if s and s["z"] == s["z"]]
    return sorted(r, key=lambda x: -abs(x[1]["z"]))
def future_sentence():
    p = next((x for x in F.get("products", []) if x["code"] == "FGBL"), None)
    if not p or not p["contracts"]: return None
    c0 = next((c for c in p["contracts"] if F.get("active") and c["expiry"].startswith(F["active"])), p["contracts"][0])       # the contract month followed
    ctd = next((b for b in c0.get("basket", []) if b.get("ctd")), None)
    H = c0.get("implied") or {}; y = H["yield"][-1] if H.get("dates") and H["dates"][-1] == F.get("asof") else None
    return (f"Bund future {c0['label']} settled at {num(c0['settle'], 2)}" + (f", implied yield {num(y, 3)} %" if y is not None else "")
            + (f"; cheapest to deliver {num(ctd['coupon'], 2)}% {dt.date.fromisoformat(ctd['maturity']).strftime('%b %Y')}" if ctd else "")
            + (f" (settlement of {short(F['asof'])})" if F.get("asof") and F["asof"] != CLOSE else "") + ".")

# ---- largest moves: one row per family, then the five largest
def day_move(u):
    v = u["values"]; L = len(v); k = 100 if u["unit"] == "pct" else 1
    if L < 22: return None
    ch = np.array([(v[i] - v[i - 1]) * k for i in range(max(1, L - N), L)]); sd = ch.std(ddof=1)
    return (ch[-1], ch[-1] / sd) if len(ch) >= 20 and sd > 0 else None
best = {}
for u in VIS:
    if not (u["cat"] == "slope" or (u["cat"] == "futures" and not u.get("level")) or (u["cat"] in ("outright", "spread") and u["tenor"] in HEADLINE)) or u["dates"][-1] != CLOSE: continue
    m = day_move(u)
    if not m or still(m[0]): continue
    key = u["country"] + " " + u["cat"]
    if key not in best or abs(m[1]) > abs(best[key][1][1]): best[key] = (u, m)
movers = sorted(best.values(), key=lambda x: -abs(x[1][1]))[:5]

focus = "DE" if "DE" in SEL else SEL[0]
lines = {}
for c in P["countries"]:
    if c not in (focus, "DE"):
        # the spread from the daily yields, unless the futures-implied spread has a later day (Italy: the Banca d'Italia file is monthly)
        a, f = (spread_unit(c) if c in SEL else None), fut_unit(c)
        t = fut_sentence(c) if f and (not a or f["dates"][-1] > a["dates"][-1]) else spread_sentence(c) if a else None
        if t: lines[NAME[c]] = t
lines["Curve"] = shape_sentence(focus)
rz = ranked_z()
if rz: lines["Stretched"] = (f"{rz[0][0]['name']} is the most stretched level on a {LABEL} window: z-score {num(rz[0][1]['z'], 2, True)}, percentile {num(rz[0][1]['pct'], 0)}."
                             + (f" Data to {short(rz[0][0]['dates'][-1])}." if rz[0][0]["dates"][-1] < CLOSE else ""))
def bond_sentence():
    """German bonds against the Bundesbank curve, from the bonds file next to the market file: richest, cheapest, and the most unusual against its own history."""
    p = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "bonds.json")
    if not os.path.exists(p) or "DE" not in P["countries"]: return None
    B = json.load(open(p))
    if not B.get("stats") or not isinstance(B.get("dates"), list) or not isinstance(B.get("bonds"), list): return None
    live = [b for b in B["bonds"] if b["date"] == B["asof"]]
    if len(live) < 3: return None
    by = sorted(live, key=lambda b: b["resid"]); rich, cheap = by[0], by[-1]
    zs = sorted((b for b in live if b.get("z") is not None), key=lambda b: -abs(b["z"])); top = zs[0] if zs else None
    nm = lambda b: f"{num(b['coupon'], 2)}% {dt.date.fromisoformat(b['maturity']).strftime('%b %Y')}"
    return (f"Against the Bundesbank curve the richest German bond is the {nm(rich)} ({num(rich['resid'], 1, True)} bp) and the cheapest the {nm(cheap)} ({num(cheap['resid'], 1, True)} bp)"
            + (f"; the most unusual against its own history is the {nm(top)}, z-score {num(top['z'], 2, True)} over {top['n']} days" if top else "") + (f" (prices of {short(B['asof'])})" if B["asof"] != CLOSE else "") + ".")
lines["Bonds"] = bond_sentence()
lines["Futures"] = future_sentence()
def ecb_sentence():
    """What the ECB dated futures price, from the short-rate file next to the market file: the next decision and the total to the last period listed."""
    if not os.path.exists(_sp): return None
    K = json.load(open(_sp)); ms = K.get("meetings") or []; m = next((x for x in ms if x.get("meeting")), None)
    if not m: return None
    last = ms[-1]; word = lambda v: "no change" if still(v) else f"{bp(v)} bp"
    return (f"Eurex futures price {word(m['step'])} for the ECB decision of {short(m['meeting'])}"
            + (f", {word(last['cum'])} in total by {dt.date.fromisoformat(last['start']).strftime('%b %Y')}" if last is not m else "")
            + (f" (settlement of {short(K['asof'])})" if K["asof"] != CLOSE else "") + ".")
lines["ECB"] = ecb_sentence()
tenors = [t for t in LADDER if any(f"{c}_{t}Y" in BY for c in SEL)]
ladder = []
for c in SEL:
    us = [BY.get(f"{c}_{t}Y") for t in tenors]
    ladder.append([level(u) if u else DASH for u in us]); ladder.append([bp(change(u)) if u else DASH for u in us])
print(json.dumps(dict(close=CLOSE, headline=close_sentence(focus), lines=lines,
    movers=[[u["name"], level(u) + (" %" if u["unit"] == "pct" else " bp"), bp(m[0]), num(m[1], 1, True)] for u, m in movers],
    extremes=[[u["name"] + (f" {short(u['dates'][-1])}" if u["dates"][-1] < CLOSE else ""), num(s["z"], 2, True)] for u, s in rz[:6]],      # a line older than the page shows its date
    tenors=[f"{t}Y" for t in tenors], ladder=ladder), ensure_ascii=False))
