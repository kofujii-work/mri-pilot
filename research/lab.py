"""検証の土台: データ、3倍ETFの合成、シミュレーターの呼び出し。"""
import csv, ctypes as C, math, subprocess, sys
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent))
so = Path("/tmp/sim.so")
subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", so, H / "sim.c", "-lm"], check=True)
L = C.CDLL(str(so))
class P(C.Structure):
    _fields_ = [(k, C.c_double) for k in "w band frac cost cap tax cash0 contrib".split()] + [(k, C.c_int) for k in "mode period offset lag integer f_cost f_macd f_month f_event dir ramp".split()]
R = np.dtype([(k, "f8") for k in "final net maxdd under trades tax paid".split()])
BASE = dict(w=.5, band=.05, frac=1, cost=.00495, cap=22, tax=.20315, cash0=10000, contrib=0, mode=3, period=252, offset=0, lag=1, integer=1, f_cost=1, f_macd=1, f_month=1, f_event=1, dir=0, ramp=0)
def cfg(**k): return P(**{**BASE, **k})
ptr = lambda a: a.ctypes.data_as(C.c_void_p)
rd = lambda n, c=1: {int(r[0]): float(r[c]) for r in list(csv.reader((H / "data" / f"{n}.csv").open()))[1:]}
FEE = .0095
JP = {**{y: 6 for y in range(1965, 1991)}, 1991: 7.5, 1992: 4.7, 1993: 3.1, 1994: 2.2, 1995: 1.2, **{y: .4 for y in range(1996, 2001)}, **{y: .1 for y in range(2001, 2007)}, 2007: .5, 2008: .5, **{y: .05 for y in range(2009, 2025)}, 2025: .5, 2026: .8}

def rf_series(days, jp=False):
    if jp: return np.array([JP[d // 10000] / 100 for d in days])
    i = rd("IRX"); ks = np.array(sorted(i)); v = np.array([max(i[k], 0) for k in ks]) / 100
    return v[np.maximum(np.searchsorted(ks, days, side="right") - 1, 0)]
def div(name, days):
    """配当利回り(年)。NDXはQQQの実績、1999年より前は0.3%と置く。S&P500はシラー教授の月次。"""
    if name == "NDX":
        c, a = rd("QQQ"), rd("QQQ", 2); out = {}
        for y in range(1999, 2027):
            k = [d for d in sorted(c) if d // 10000 == y]
            out[y] = max(0, (a[k[-1]] / a[k[0]]) / (c[k[-1]] / c[k[0]]) - 1) * 252 / len(k)
        return np.array([out.get(d // 10000, .003) for d in days])
    if name == "SPX":
        m = {int(r["Date"][:7].replace("-", "")): float(r["Dividend"]) / float(r["SP500"]) for r in csv.DictReader(open("/tmp/sp.csv")) if float(r["Dividend"] or 0) > 0}
        ks = np.array(sorted(m)); v = np.array([m[k] for k in ks])
        return v[np.maximum(np.searchsorted(ks, np.array(days) // 100, side="right") - 1, 0)]
    return np.full(len(days), .008 if name == "N225" else .007)

class Mkt:
    def __init__(s, name, spread, real=True):
        px = rd(name); s.name = name; s.days = np.array(sorted(px)); p = np.array([px[d] for d in s.days])
        s.r = np.r_[0, p[1:] / p[:-1] - 1]; s.rf = rf_series(s.days, name == "N225"); s.dv = div(name, list(s.days))
        s.mon = (s.days // 100).astype("i4"); s.yr = (s.days // 10000).astype("i4"); s.spread = spread
        s.one = s.r + s.dv / 252 - .002 / 252
        s.lev = {1: s.one}
        for k in (2, 3): s.lev[k] = np.maximum(-1, k * (s.r + s.dv / 252) - ((k - 1) * (s.rf + spread) + FEE) / 252)
        s.syn3 = s.lev[3].copy()
        if real and name in ("NDX", "SOX", "SPX"):
            a = rd({"NDX": "TQQQ", "SOX": "SOXL", "SPX": "UPRO"}[name], 2); prev = None
            for i, d in enumerate(s.days):
                if d in a:
                    if prev is not None and s.days[i - 1] == prev: s.lev[3][i] = a[d] / a[prev] - 1
                    prev = d
        s.cash = s.rf / 252; s.gate = {k: s.mkgate(v) for k, v in s.lev.items()}; s.ev, s.flag = events(s.days)
    def mkgate(s, r):
        g = np.zeros(len(r), "i1"); q = np.cumprod(1 + r) * 50; L.gates(len(r), ptr(q), ptr(s.mon), ptr(g)); return g
    def run(s, starts, n, lev=3, **k):
        st = np.asarray(starts, "i4"); ln = np.full(len(st), n, "i4") if np.isscalar(n) else np.asarray(n, "i4"); o = np.zeros(len(st), R); c = cfg(**k)
        L.batch(len(st), ptr(st), ptr(ln), ptr(s.lev[lev]), ptr(s.cash), ptr(s.gate[lev]), ptr(s.ev), ptr(s.mon), ptr(s.yr), C.byref(c), ptr(o)); return o
    def curve(s, a, n, lev=3, **k):
        a, n = int(a), int(n)
        o = np.zeros(1, R); c = cfg(**k); v = np.zeros(n)
        L.sim(n, *(ptr(x[a:a + n].copy()) for x in (s.lev[lev], s.cash, s.gate[lev], s.ev, s.mon, s.yr)), C.byref(c), ptr(o), ptr(v)); return o[0], v
    def month_starts(s, frm=0): return np.array([i for i in range(1, len(s.days)) if s.mon[i] != s.mon[i - 1] and s.days[i] >= frm])

def events(days, pit=True, minm=60):
    """その時点で分かる値だけで +1σ/+2σ を作る(履歴60か月から、最長360か月)。"""
    h = {int(r[0]): float(r[1]) for r in list(csv.reader((H.parent / "store/vix.csv").open()))[1:]}
    m = {}
    for d in sorted(h): m[d // 100] = max(m.get(d // 100, 0), h[d])
    ks = sorted(m); lx = np.array([math.log10(m[k]) for k in ks]); lim = {}
    for i, k in enumerate(ks):
        w = lx[max(0, i - 360):i] if pit else lx[:360] if i < 360 else lx[i - 360:i]
        if len(w) >= minm: lim[k] = (10 ** (w.mean() + w.std(ddof=1)), 10 ** (w.mean() + 2 * w.std(ddof=1)))
    f = np.zeros(len(days), "i1")
    for i, d in enumerate(days):
        if d in h and d // 100 in lim: a, b = lim[d // 100]; f[i] = 2 if h[d] > b else 1 if h[d] >= a else 0
    e = np.zeros(len(days), "i4"); L.events(len(days), ptr(f), ptr(e)); return e, f
