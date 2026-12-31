"""複数資産の土台: 金と債券の日次、売買。"""
import io, contextlib
from lab import *
subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", "/tmp/multi.so", H / "multi.c", "-lm"], check=True)
Z = C.CDLL("/tmp/multi.so"); Z.simw.restype = Z.kingold.restype = C.c_double; D = C.c_double
def ret_on(days, d):
    """他の市場の価格系列を days に合わせ、その間の騰落を1日ずつ割り当てる"""
    k = np.array(sorted(d)); v = np.array([d[x] for x in k]); j = np.searchsorted(k, days, side="right") - 1; p = np.where(j >= 0, v[np.maximum(j, 0)], np.nan); r = np.r_[0, p[1:] / p[:-1] - 1]; return np.where(np.isfinite(r), r, 0)
def gold(days):
    g = {int(r[0][:7].replace("-", "")): float(r[1]) for r in list(csv.reader(open("/tmp/gold.csv")))[1:]}; mon = np.asarray(days) // 100; r = np.zeros(len(days)); ks = sorted(g)
    for a, b in zip(ks, ks[1:]):                          # 2000年8月までは月平均を月内で均等に割る
        ix = np.where(mon == b)[0]
        if len(ix) and b <= 200008: r[ix] = (g[b] / g[a]) ** (1 / len(ix)) - 1
    f, l = ret_on(days, rd("GOLD")), ret_on(days, rd("GLD", 2)); d = np.asarray(days); r = np.where((d > 20000831) & (d <= 20041118), f, r); r = np.where(d > 20041118, l + .003 / 252, r); return r - .001 / 252
def bond(days, n=10, name="TNX"):
    y = rd(name); k = np.array(sorted(y)); v = np.array([y[x] for x in k]) / 100; y = v[np.maximum(np.searchsorted(k, days, side="right") - 1, 0)]; r = np.zeros(len(days)); y0, y1 = y[:-1], y[1:]
    r[1:] = y0 / 252 - (1 - (1 + y1) ** -n) / np.maximum(y1, 1e-4) * (y1 - y0) - .0015 / 252; return r
def simw(m, R_, T, trig, a, b, band=1., tax=.20315, cost=.00495):
    a, b = int(a), int(b); n = b - a; A = R_.shape[1]; c = np.zeros(n); t = D(); x = [np.ascontiguousarray(z[a:b]) for z in (R_, m.cash, m.yr, T, trig.astype("i1"))]
    v = Z.simw(n, A, ptr(x[0]), ptr(x[1]), ptr(x[2]), ptr(x[3]), ptr(x[4]), D(band), D(cost), D(tax), ptr(c), C.byref(t)); return v / 1e4, c, t.value
def king(m, g_, G, a, b, band=.15, contrib=0, tax=.20315, cost=.00495, lev=3):
    a, b = int(a), int(b); n = b - a; R_ = np.c_[m.lev[lev], G][a:b].copy(); c = np.zeros(n); t, p = D(), D(); x = [z[a:b].copy() for z in (m.cash, m.gate[lev], m.ev, m.mon, m.yr)]
    v = Z.kingold(n, ptr(R_), *(ptr(z) for z in x), D(band), D(g_), D(contrib), D(cost), D(tax), ptr(c), C.byref(t), C.byref(p)); return v / p.value, c, t.value
def stats(v, m, a):
    mon, cash = m.mon[a:a + len(v)], m.cash[a:a + len(v)]; e = np.r_[np.where(mon[1:] != mon[:-1])[0], len(v) - 1]; c = np.cumprod(1 + cash); r, f = v[e][1:] / v[e][:-1] - 1, c[e][1:] / c[e][:-1] - 1; x = r - f; dd = v / np.maximum.accumulate(v) - 1
    return dict(cagr=((v[-1] / v[0]) ** (252 / len(v)) - 1) * 100, vol=r.std(ddof=1) * 12 ** .5 * 100, sr=x.mean() / x.std(ddof=1) * 12 ** .5, dd=dd.min() * 100, ulcer=np.sqrt((dd ** 2).mean()) * 100), x
