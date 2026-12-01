"""Euro area government yield curves of the ECB: the curve of the AAA-rated issuers and the curve of all issuers, daily since 2015.
Writes data/eacurve.json.

The ECB fits a Svensson curve each day and publishes its six parameters. Everything here is computed from those parameters:
  instantaneous forward   f(t) = b0 + b1 e^(-t/tau1) + b2 (t/tau1) e^(-t/tau1) + b3 (t/tau2) e^(-t/tau2)
  spot rate               z(t) = b0 + b1 (1 - e^(-t/tau1)) / (t/tau1) + b2 ((1 - e^(-t/tau1)) / (t/tau1) - e^(-t/tau1)) + b3 ((1 - e^(-t/tau2)) / (t/tau2) - e^(-t/tau2))
Both are continuously compounded, in %; the discount factor is d(t) = exp(-z(t) t / 100).

The ECB's own spot, forward and par rates are continuously compounded (its par yield is a continuous coupon stream: (1 - d(T)) / integral of d).
Each run recomputes them and compares with the figures the ECB publishes for the last days: that is the check that the parameters are read right.
The site shows rates the way its other yields are quoted, with annual compounding:
  par yield of T years, annual coupons    (1 - d(T)) / (d(1) + ... + d(T))
  rate of a years starting in s years     (d(s) / d(s + a))^(1/a) - 1
"""
import csv, datetime as dt, io, json, math, pathlib

API = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F."
CURVES = [("AAA", "G_N_A", "AAA-rated issuers"), ("ALL", "G_N_C", "all issuers")]
PARAMS = ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")
START = "2015-01-01"
TENORS = [2, 5, 10, 30]                                  # par yields kept as series (the snapshots carry every maturity of the grid)
FORWARDS = [(1, 1), (2, 1), (5, 5), (10, 10)]            # (start in years, length in years)
GRID = [0.25, 0.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30]      # maturities of the curve snapshots
PUBLISHED = "SR_1Y+SR_2Y+SR_5Y+SR_10Y+SR_30Y+PY_2Y+PY_5Y+PY_10Y+PY_30Y+IF_1Y+IF_5Y+IF_10Y"
MAT = {"3M": 0.25, "1Y": 1, "2Y": 2, "5Y": 5, "10Y": 10, "30Y": 30}
KEEP = 10            # days whose parameters are stored in the data file, for the independent check
MIN_DAYS = 2000      # fewer days of parameters than this: the download is not the history expected


def spot(p, t):
    a, b = t / p["TAU1"], t / p["TAU2"]; ea, eb = math.exp(-a), math.exp(-b)
    return p["BETA0"] + p["BETA1"] * (1 - ea) / a + p["BETA2"] * ((1 - ea) / a - ea) + p["BETA3"] * ((1 - eb) / b - eb)


def inst_forward(p, t):
    a, b = t / p["TAU1"], t / p["TAU2"]
    return p["BETA0"] + p["BETA1"] * math.exp(-a) + p["BETA2"] * a * math.exp(-a) + p["BETA3"] * b * math.exp(-b)


def df(p, t): return math.exp(-spot(p, t) * t / 100)


def par_annual(p, T):
    """Par yield in % of a bond of T years (a whole number) paying once a year."""
    return 100 * (1 - df(p, T)) / sum(df(p, k) for k in range(1, T + 1))


def zero_annual(p, t):
    """Zero-coupon yield in %, annual compounding."""
    return 100 * (math.exp(spot(p, t) / 100) - 1)


def forward_annual(p, s, a):
    """Rate in % of a years starting in s years, annual compounding."""
    return 100 * ((df(p, s) / df(p, s + a)) ** (1 / a) - 1)


def par_ecb(p, T, n=4000):
    """The ECB's par yield in %: a continuous coupon stream, continuous compounding (midpoint rule on n steps)."""
    h = T / n
    return 100 * (1 - df(p, T)) / (sum(df(p, (i + 0.5) * h) for i in range(n)) * h)


def read(text):
    """csv of the ECB (data only) -> {date: {data type: value}}."""
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        try: out.setdefault(r["TIME_PERIOD"], {})[r["DATA_TYPE_FM"]] = float(r["OBS_VALUE"])
        except (KeyError, ValueError): pass
    return out


def german_block(params, log):
    """Zero-coupon and forward rates of the German curve of the Bundesbank, from its six parameters of each day: {date: {B0, B1, B2, B3, T1, T2}}.
    The Bundesbank's zero-coupon rate is compounded once a year (the convention that gives back its published par yields), so the discount factor is
    d(t) = (1 + z(t)) ^ -t and a rate of a years starting in s years is (d(s) / d(s + a)) ^ (1 / a) - 1. Same maturities and forwards as the ECB curves."""
    def z(q, t):
        a, b = t / q["T1"], t / q["T2"]; ea, eb = math.exp(-a), math.exp(-b)
        return q["B0"] + q["B1"] * (1 - ea) / a + q["B2"] * ((1 - ea) / a - ea) + q["B3"] * ((1 - eb) / b - eb)
    d = lambda q, t: (1 + z(q, t) / 100) ** -t
    days = sorted(params)
    if len(days) < MIN_DAYS: raise RuntimeError(f"German curve: {len(days)} days of parameters")
    zero = {str(t): [round(z(params[x], t), 4) for x in days] for t in TENORS}
    fwd = {f"{s}Y{a}Y": [round(100 * ((d(params[x], s) / d(params[x], s + a)) ** (1 / a) - 1), 4) for x in days] for s, a in FORWARDS}
    back = lambda k: days[-1 - k] if len(days) > k else None
    snap = {name: dict(date=x, zero=[round(z(params[x], t), 4) for t in GRID]) for name, x in (("last", back(0)), ("1D", back(1)), ("1W", back(5)), ("1M", back(21)), ("3M", back(63))) if x}
    log(f"German curve of the Bundesbank to {days[-1]}: {len(days)} days since {days[0]}; zero 10Y {zero['10'][-1]:.3f}, 1y1y {fwd['1Y1Y'][-1]:.3f}, 5y5y {fwd['5Y5Y'][-1]:.3f}, 10y10y {fwd['10Y10Y'][-1]:.3f}")
    return dict(name="Germany, Bundesbank curve", source="bbk_curve", dates=days, zero=zero, forward=fwd, snapshot=snap)


def build(get, log, prev=None, germany=None):
    """germany: the Bundesbank curve parameters by day (days whose curve is a poor fit already taken out), for the German zero-coupon and forward rates."""
    curves, checks = [], []
    for code, key, label in CURVES:
        P = read(get(f"{API}{key}.SV_C_YM.{'+'.join(PARAMS)}?format=csvdata&detail=dataonly&startPeriod={START}", accept="text/csv"))
        days = sorted(d for d, v in P.items() if all(k in v for k in PARAMS) and v["TAU1"] > 0 and v["TAU2"] > 0)
        if len(days) < MIN_DAYS: raise RuntimeError(f"{label}: {len(days)} days of parameters")
        # the ECB's own rates on the last days, recomputed from the parameters
        pub = read(get(f"{API}{key}.SV_C_YM.{PUBLISHED}?format=csvdata&detail=dataonly&lastNObservations=5", accept="text/csv"))
        worst = n = 0
        for d, v in pub.items():
            if d not in P: continue
            for name, val in v.items():
                kind, m = name.split("_")
                if m not in MAT: continue
                t = MAT[m]
                mine = spot(P[d], t) if kind == "SR" else inst_forward(P[d], t) if kind == "IF" else par_ecb(P[d], t)
                worst = max(worst, abs(mine - val) * 100); n += 1
        if not n: raise RuntimeError(f"{label}: no published rate to compare with")
        if worst > 0.05: raise RuntimeError(f"{label}: {worst:.3f} bp away from the rates the ECB publishes")
        checks.append(dict(curve=code, figures=n, days=len(pub), worst_bp=round(worst, 4), last=max(pub)))
        par = {t: [round(par_annual(P[d], t), 4) for d in days] for t in TENORS}
        fwd = {f"{s}Y{a}Y": [round(forward_annual(P[d], s, a), 4) for d in days] for s, a in FORWARDS}
        back = lambda k: days[-1 - k] if len(days) > k else None
        snap = {name: dict(date=d, par=[round(par_annual(P[d], int(t)), 4) if t == int(t) and t >= 1 else None for t in GRID], zero=[round(zero_annual(P[d], t), 4) for t in GRID])
                for name, d in (("last", back(0)), ("1D", back(1)), ("1W", back(5)), ("1M", back(21)), ("3M", back(63))) if d}
        curves.append(dict(code=code, key=key, name=label, dates=days, par={str(t): v for t, v in par.items()}, forward=fwd, snapshot=snap,
                           params={d: {k: P[d][k] for k in PARAMS} for d in days[-KEEP:]}))
        log(f"ECB curve of {label} to {days[-1]}: {len(days)} days since {days[0]}; par 2Y {par[2][-1]:.3f}, 10Y {par[10][-1]:.3f}, 30Y {par[30][-1]:.3f}; 5y5y {fwd['5Y5Y'][-1]:.3f}; "
            f"{n} rates of the ECB recomputed within {worst:.4f} bp")
    asof = min(c["dates"][-1] for c in curves)
    note = ("Two curves the ECB fits each day on euro area central government bonds: one on the issuers rated AAA, one on all issuers. The ECB publishes the six parameters of each curve; every rate here is computed from them. "
            "The ECB quotes its own rates with continuous compounding; this page converts them to annual compounding and annual coupons, the convention of the country par yields of the site, "
            "so the AAA 10-year par yield can be read against the German one. Each run recomputes the ECB's published spot, forward and par rates of the last days from the parameters and stops if they differ. "
            "The difference between the two curves is the extra yield of the euro area as a whole over its AAA-rated issuers; it is a difference of two fitted curves, not a traded spread. "
            "The ECB publishes a day's curve around noon on the next business day.")
    out = dict(asof=asof, sources=["ecb_yc"], note=note, grid=GRID, curves=curves, checks=checks)
    if germany:
        try: out["germany"] = german_block(germany, log)
        except Exception as e: log(f"  German zero-coupon and forward rates: not computed ({e!r})")
    return out


def write(obj, path):
    """indent=1, each long array on one line."""
    held = []
    def hold(v): held.append(json.dumps(v, separators=(",", ":"))); return f"@@array-{len(held) - 1}@@"
    def flat(c):
        return dict(c, dates=hold(c["dates"]), par={k: hold(v) for k, v in c["par"].items()}, forward={k: hold(v) for k, v in c["forward"].items()},
                    snapshot={k: dict(v, par=hold(v["par"]), zero=hold(v["zero"])) for k, v in c["snapshot"].items()})
    g = obj.get("germany"); extra = {}
    if g: extra["germany"] = dict(g, dates=hold(g["dates"]), zero={k: hold(v) for k, v in g["zero"].items()}, forward={k: hold(v) for k, v in g["forward"].items()},
                                  snapshot={k: dict(v, zero=hold(v["zero"])) for k, v in g["snapshot"].items()})
    txt = json.dumps(dict(obj, grid=hold(obj["grid"]), curves=[flat(c) for c in obj["curves"]], **extra), indent=1)
    for i, a in enumerate(held): txt = txt.replace(f'"@@array-{i}@@"', a)
    pathlib.Path(path).write_text(txt)
