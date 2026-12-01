"""German inflation-linked Federal bonds: real yields, breakevens and the price index they follow. Writes data/inflation.json.

Source of the bonds: the Bundesbank's daily reference price and yield of each listed Federal security (series BBSSY, by ISIN).
A linker is quoted before indexation, so the yield the Bundesbank computes on its price (ISMA method) is a real yield. This was checked on
25 Nov 2026: the yield function of pipeline/update.py gives back the Bundesbank yield of the three linkers within 0.12 bp over 400 days,
with coupons of 0.50 %, 0.10 % and 0.10 % (the Bundesbank title of the last two shows 0,000, the prices say 0.10).

- breakeven = yield of a nominal Federal bond of a close maturity minus the real yield of the linker, in basis points (a plain difference, the quoting convention);
- index ratio = dirty price / (clean price + accrued interest): what the Bundesbank's two prices imply for the indexation since issue;
- the index: euro area HICP excluding tobacco (Eurostat prc_hicp_minr, TOT_X_TBC), monthly. The bonds follow it with a lag of about three months.
"""
import datetime as dt, json

START = "2015-01-01"
HICP = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?format=JSON&lang=EN&geo=EA&coicop18=TOT_X_TBC&sinceTimePeriod=2014-01"
# linker, then the nominal Federal bond used as its comparator: the listed bond with the nearest maturity among those tested on 25 Nov 2026
LINKERS = [
    dict(id="2030", isin="DE0001030559", name="Bund€i 0.50% Apr 2030", coupon=0.5, maturity="2030-04-15",
         comp=dict(isin="DE0001102499", name="Bund 0% Feb 2030", coupon=0.0, maturity="2030-02-15")),
    dict(id="2033", isin="DE0001030583", name="Bund€i 0.10% Apr 2033", coupon=0.1, maturity="2033-04-15",
         comp=dict(isin="DE000BU2Z007", name="Bund 2.30% Feb 2033", coupon=2.3, maturity="2033-02-15")),
    dict(id="2046", isin="DE0001030575", name="Bund€i 0.10% Apr 2046", coupon=0.1, maturity="2046-04-15",
         comp=dict(isin="DE0001102341", name="Bund 2.50% Aug 2046", coupon=2.5, maturity="2046-08-15")),
]


def accrued(coupon, maturity, vd):
    """Accrued interest of an annual coupon on the value date, actual/actual."""
    m = dt.date.fromisoformat(maturity); nxt = dt.date(vd.year, m.month, m.day)
    if nxt <= vd: nxt = dt.date(vd.year + 1, m.month, m.day)
    prev = dt.date(nxt.year - 1, m.month, m.day)
    return coupon * (vd - prev).days / (nxt - prev).days


def hicp(get):
    js = json.loads(get(HICP)); dims = js["id"]; size = js["size"]; cat = {d: js["dimension"][d]["category"]["index"] for d in dims}
    times = sorted(cat["time"], key=cat["time"].get)
    def val(unit, t):
        i = 0
        for d, n in zip(dims, size): i = i * n + (cat[d][unit] if d == "unit" else cat[d][t] if d == "time" else 0)
        return js["value"].get(str(i))
    rows = [(t, val("I15", t), val("RCH_A", t)) for t in times]; rows = [r for r in rows if r[1] is not None]
    return dict(label="Euro area HICP excluding tobacco, 2015 = 100", updated=js.get("updated"), dates=[r[0] + "-01" for r in rows], index=[r[1] for r in rows], yoy=[r[2] for r in rows])


def build(get, log, bond_prices, value_date, prev=None, today=None):
    """Returns the dict for data/inflation.json. A bond the Bundesbank does not answer for keeps its previous series."""
    end = (today or dt.date.today()).isoformat(); bonds = []; old = {b["id"]: b for b in (prev or {}).get("bonds", [])}
    for L in LINKERS:
        try:
            a, b = bond_prices(L["isin"], START, end), bond_prices(L["comp"]["isin"], START, end)
            rd = sorted(d for d in a if "REN" in a[d]); bd = [d for d in rd if d in b and "REN" in b[d]]
            if len(rd) < 30 or len(bd) < 30: raise RuntimeError(f"{len(rd)} real yields, {len(bd)} dates in common with the comparator")
            last = rd[-1]; vd = value_date(last); px = a[last]
            ratio = round(px["KDP"] / (px["KCP"] + accrued(L["coupon"], L["maturity"], vd)), 5) if "KCP" in px and "KDP" in px else None
            bonds.append(dict(id=L["id"], isin=L["isin"], name=L["name"], coupon=L["coupon"], maturity=L["maturity"], comp=L["comp"], asof=last,
                              price=px.get("KCP"), dirty=px.get("KDP"), ratio=ratio,
                              real=dict(dates=rd, values=[round(a[d]["REN"], 4) for d in rd]),
                              breakeven=dict(dates=bd, values=[round((b[d]["REN"] - a[d]["REN"]) * 100, 2) for d in bd], nominal=[round(b[d]["REN"], 4) for d in bd])))
        except Exception as e:
            log(f"  inflation {L['name']}: {e}; previous series kept")
            if L["id"] in old: bonds.append(old[L["id"]])
    if not bonds: log("inflation: no bond read; previous file kept"); return prev
    try: idx = hicp(get)
    except Exception as e:
        log(f"  inflation, Eurostat price index: {e}; previous figures kept"); idx = (prev or {}).get("hicp")
    log("inflation: " + "; ".join(f"{b['name']} real {b['real']['values'][-1]} %, breakeven {b['breakeven']['values'][-1]} bp on {b['breakeven']['dates'][-1]}" for b in bonds)
        + (f"; HICP ex tobacco {idx['dates'][-1][:7]} {idx['index'][-1]}, {idx['yoy'][-1]} % a year" if idx else ""))
    note = ("Real yields: the yield the Bundesbank computes on the daily reference price of each inflation-linked Federal bond (ISMA method). A linker is quoted before indexation, so this is a real yield. "
            "Breakeven: yield of the nominal Federal bond named in the table minus that real yield, a plain difference in basis points. The two bonds do not mature on the same day "
            "(two to four months apart), and a linker is less liquid than a nominal bond: the breakeven is not a pure inflation expectation. "
            "Index ratio: dirty price divided by clean price plus accrued interest, what the two Bundesbank prices imply for the indexation since issue. "
            "The bonds follow the euro area HICP excluding tobacco with a lag of about three months; the chart shows its annual rate. "
            "Germany stopped issuing inflation-linked bonds in 2024, so there are three lines and no new one. No free daily price was found for French or Italian linkers.")
    return dict(asof=max(b["asof"] for b in bonds), sources=["bbk_prices", "eurostat_hicp"], note=note, bonds=bonds, hicp=idx)


def write(obj, path):
    """One bond per line."""
    head = {k: v for k, v in obj.items() if k not in ("bonds", "hicp")}
    path.write_text(json.dumps(head, separators=(",", ":"), ensure_ascii=False)[:-1] + ',"bonds":[\n' + ",\n".join(json.dumps(b, separators=(",", ":"), ensure_ascii=False) for b in obj["bonds"])
                    + '\n],"hicp":' + json.dumps(obj.get("hicp"), separators=(",", ":"), ensure_ascii=False) + "}\n")
