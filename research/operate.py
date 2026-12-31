"""候補の運用ルール: いつ戻すか・始め方・入金の回し方。 python research/operate.py"""
import subprocess
from stack import *
import ctypes as CT
subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", "/tmp/operate.so", str(H / "operate.c"), "-lm"], check=True); L = CT.CDLL("/tmp/operate.so"); L.run.restype = CT.c_double; d_ = CT.c_double
def P(x): return x.ctypes.data_as(CT.c_void_p)
class Day:
    """月次のトレンド系列を日にならす(月内は一定)。金は日次"""
    def __init__(s, **k):
        M = s.M = Mon(**k); m = s.m = M.m; s.n = len(m.days); mi = np.searchsorted(M.ym, m.days // 100); cnt = np.bincount(mi, minlength=len(M.ym)); s.tr = np.expm1(np.log1p(M.R[:, 4])[mi] / cnt[mi]); s.go = gold(m.days) + k.get("goldadj", 0) / 252 - .002 / 252; s.R = np.c_[m.lev[3], s.go, s.tr].copy(); s.st = np.array([x for x in m.month_starts() if x >= int(M.e[M.i0 - 1])])
    def run(s, a, b, W=(.5, .25, .25), rule=0, every=252, phase=0, band=.15, contrib=0., dep=0, ramp=0, ramp0=1, delay=8, tax=.20315):
        a, b = int(a), int(b); m = s.m; x = [np.ascontiguousarray(z[a:b]) for z in (s.R, m.cash, m.gate[3], m.ev, m.mon, m.yr)]; w = np.array(W, float); c = np.zeros(b - a); t, p, g = d_(), d_(), d_()
        v = L.run(b - a, *(P(z) for z in x), P(w), rule, every, phase, d_(band), d_(contrib), dep, ramp, ramp0, delay, d_(tax), P(c), CT.byref(t), CT.byref(p), CT.byref(g)); return v / p.value, c, g.value
D = Day(); m = D.m; E = D.n
def roll(yr, f, step=1):
    n = yr * 252; s = [x for x in D.st if x + n <= E][::step]; return s, np.array([f(int(x), int(x) + n, i) for i, x in enumerate(s)])
an = lambda v, yr: (np.asarray(v) ** (1 / yr) - 1) * 100
RU = {"毎月": dict(rule=0, every=21), "3か月": dict(rule=0, every=63), "半年": dict(rule=0, every=126), "年1回": dict(rule=0, every=252), "2年に1回": dict(rule=0, every=504), "±10幅だけ": dict(rule=1, band=.10, every=0), "±15幅だけ": dict(rule=1, band=.15, every=0), "±20幅だけ": dict(rule=1, band=.20, every=0), "年1回＋±15": dict(rule=2, band=.15), "年1回＋±20": dict(rule=2, band=.20), "年1回・5pt以上ずれたら": dict(rule=4, band=.05), "今のアプリのルール": dict(rule=3, band=.15), "戻さない": dict(rule=1, band=9., every=0)}
if __name__ == "__main__":
    a0 = int(D.st[0]); print("期間", m.days[a0], m.days[-1])
    v, c, _ = king(m, 0, np.zeros(E), a0, E); z = D.run(a0, E, W=(.5, 0, 0), rule=3, delay=1); print("検算: 待機金=現金でアプリのルール 既存", round(v, 1), "新", round(z[0], 1))
    K_ = {y: roll(y, lambda a, b, i: king(m, 0, np.zeros(E), a, b)[0])[1] for y in (10, 20)}; q = an(roll(10, lambda a, b, i: D.run(a, b, W=(.5, 0, 0), rule=3, delay=1)[0])[1], 10); print("検算 10年分布 新", np.percentile(q, [50, 10, 0]).round(1), "相関", np.corrcoef(q, an(K_[10], 10))[0, 1].round(3)); print("今の方法(現金) 10年", np.percentile(an(K_[10], 10), [50, 10, 0]).round(1), "20年", np.percentile(an(K_[20], 20), [50, 10, 0]).round(1))
    print("\n■いつ戻すか  全期間:年率/SR/下落(調整日12通りの中央) | 2006-:同 | 10年 中央/悪い1割/最悪・今の方法に勝つ | 20年 | 調整回数/年"); cut = int(np.searchsorted(m.days, 20060101))
    for k, r in RU.items():
        ev = r.get("every", 252); per = r["rule"] in (0, 2, 4) or r["rule"] == 3
        def med(a, b):
            o = []
            for ph in (range(0, ev, max(1, ev // 12)) if per else [0]):
                q = D.run(a, b, phase=ph, **{"every": 252, **r}); h = stats(q[1], m, a)[0]; o.append((an(q[0], (b - a) / 252), h["sr"], h["dd"], q[2] / ((b - a) / 252)))
            return np.median(np.array(o, float), 0)
        f, g = med(a0, E), med(cut, E); t = [];
        for y in (10, 20): q = an(roll(y, lambda a, b, i: D.run(a, b, phase=(i * 21) % max(1, ev or 252), **{"every": 252, **r})[0])[1], y); t.append("/".join(f"{x:.1f}" for x in np.percentile(q, [50, 10, 0])) + f"・{np.mean(q > an(K_[y], y))*100:.0f}%")
        print(f"  {k:14s} {f[0]:.1f}/{f[1]:.2f}/{f[2]:.0f} | {g[0]:.1f}/{g[1]:.2f}/{g[2]:.0f} | {t[0]} | {t[1]} | {f[3]:.2f}")
    print("\n■受渡し待ち(TQQQを買うまでの営業日) 年1回 / 年1＋±15 / アプリのルール 10年中央・悪い1割")
    for dl in (1, 8, 15): print("  ", dl, [tuple(np.percentile(an(roll(10, lambda a, b, i: D.run(a, b, phase=i * 21 % 252, delay=dl, **RU[k])[0])[1], 10), [50, 10]).round(1)) for k in ("年1回", "年1回＋±15", "今のアプリのルール")])
    print("\n■始め方(一括) A:今の状態(TQQQ半分・残り現金)から現金を移す B:全部現金から。1年後/3年後/10年 手取り 中央/悪い1割/最悪(1.0=元本)")
    for nm, r0 in (("A", 1), ("B", 0)):
        for rp in (0, 3, 6, 12):
            o = [np.percentile(roll(y, lambda a, b, i: D.run(a, b, phase=i * 21 % 252, ramp=rp, ramp0=r0)[0])[1], [50, 10, 0]).round(2) for y in (1, 3, 10)]; q = roll(1, lambda a, b, i: D.run(a, b, phase=251, ramp=rp, ramp0=r0)[0])[1]; q0 = roll(1, lambda a, b, i: D.run(a, b, phase=251, ramp=0, ramp0=r0)[0])[1]; print(f"  {nm} {'一度に' if not rp else str(rp)+'か月で'} ", *["/".join(map(str, x)) for x in o], f"1年後に一度にを上回る {np.mean(q > q0)*100:.0f}%")
    print("\n■毎月10万円 入金の回し方(年1回) 手取り/元本 10年 中央/悪い1割/最悪 | 20年"); 
    for nm, dp in (("足りないものへ", 0), ("いつも50:25:25", 1), ("足りないものへ・MACD停止中はTQQQを買わない", 2)):
        for rn in ("年1回", "年1回＋±15", "今のアプリのルール", "戻さない"): print(f"  {nm} / {rn}", *["/".join(map(str, np.percentile(roll(y, lambda a, b, i: D.run(a, b, phase=i * 21 % 252, contrib=615., dep=dp, **RU[rn])[0])[1], [50, 10, 0]).round(2))) for y in (10, 20)])
    print("  今の方法", *["/".join(map(str, np.percentile(roll(y, lambda a, b, i: king(m, 0, np.zeros(E), a, b, contrib=615.)[0])[1], [50, 10, 0]).round(2))) for y in (10, 20)])
