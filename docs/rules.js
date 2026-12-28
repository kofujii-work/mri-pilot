// engine/rules.py と同じ判断。変更するときは両方を直し、tests/test_parity.py を通す。
(function (g) {
  const DEFAULTS = {
    kinko_target: 0.5, kinko_band: 0.15,
    core_targets: { TQQQ: 0.60, GLDM: 0.30, EDV: 0.10 },
    coef: { TQQQ: 0.075, GLDM: 0.018, EDV: 0.004 },
  };
  const o = (side, sym, qty, price, why, rule) => ({ side, sym, qty, price, amount: Math.round(qty * price * 100) / 100, why, rule });

  function kinko(acc, mkt, cfg = DEFAULTS) {
    const p = mkt.price, q = acc.qty, avg = acc.avg, pos = p * q, total = pos + acc.cash;
    if (!(total > 0)) return { action: 'none', why: '資産が未入力', weight: 0, order: null };
    const w = pos / total, t = cfg.kinko_target, band = cfg.kinko_band, gap = t * total - pos, r = { weight: w, order: null };
    const mk = (side, n, why, rule) => n ? o(side, acc.sym, n, p, why, rule) : null;
    if (q === 0) return { ...r, action: 'buy', why: '初回。半分を対象資産に入れる', order: mk('buy', Math.floor(gap / p), '50:50で開始', 'start') };
    if (mkt.event && gap > 0) return { ...r, action: 'event', why: 'VIXイベント中。平均取得単価を無視して50:50へ', order: mk('buy', Math.floor(gap / p), 'VIXイベント', 'event') };
    if (w > t + band) {
      if (p <= avg) return { ...r, action: 'wait', why: '比率は上だが平均取得単価以下。上回るまで売らない' };
      return { ...r, action: 'sell', why: '上昇で比率が崩れた。50:50へ利確', order: mk('sell', Math.floor(-gap / p), '利確リバランス', 'take') };
    }
    if (w < t - band) {
      if (p >= avg) return { ...r, action: 'wait', why: '比率は下だが平均取得単価以上。買わない' };
      if (acc.boughtMonth === mkt.month) return { ...r, action: 'wait', why: '今月は買いリバランス済み' };
      if (mkt.macdBlocked) return { ...r, action: 'wait', why: '月足MACDで停止中（' + mkt.macdReason + '）' };
      return { ...r, action: 'buy', why: '下落で比率が崩れ、買いの条件がそろった', order: mk('buy', Math.floor(gap / p), '買いリバランス', 'dip') };
    }
    return { ...r, action: 'none', why: '許容範囲（35〜65%）の中。何もしない' };
  }

  // 入金の配り方。入金後の全体で目標比率に届く分だけ買い、残りは待機金。目標を飛び越えない
  function deposit(acc, price, dep, blocked, cfg = DEFAULTS) {
    if (blocked) return null;   // 月足MACDが買い停止の間は全額を待機金へ
    const pos = price * acc.qty, need = cfg.kinko_target * (pos + acc.cash) - pos;
    const n = Math.floor(Math.max(0, Math.min(need, dep, acc.cash)) / price);
    return n ? o('buy', acc.sym, n, price, '入金で比率をそろえる', 'deposit') : null;
  }

  const strength = p => Math.max(0, 2 * (p - 0.5)) ** 3;

  function core(acc, mkt, cfg = DEFAULTS) {
    const syms = Object.keys(cfg.core_targets).filter(s => mkt.price[s]), val = {};
    syms.forEach(s => val[s] = ((acc.pos[s] || {}).qty || 0) * mkt.price[s]);
    const total = syms.reduce((a, s) => a + val[s], 0) + acc.cash;
    if (!(total > 0)) return { action: 'none', why: '資産が未入力', orders: [] };
    if (mkt.event) {
      const n = mkt.price.TQQQ ? Math.floor(acc.cash / mkt.price.TQQQ) : 0;
      return { action: 'event', why: 'VIXイベント中。待機金でTQQQを一括買い', orders: n ? [o('buy', 'TQQQ', n, mkt.price.TQQQ, 'VIXイベント。待機金を一括投入', 'event')] : [] };
    }
    if (acc.doneMonth === mkt.month) return { action: 'none', why: '今月分は実行済み', orders: [] };
    const out = [];
    for (const s of syms) {
      const p = mkt.price[s], z = mkt.cheapZ[s];
      if (z == null) continue;
      const room = cfg.core_targets[s] * total - val[s];
      if (z <= -1 && room < 0) {
        const f = z <= -3 ? 1 : z <= -2 ? 0.5 : 0.25, n = Math.floor(-room * f / p);
        if (n) out.push(o('sell', s, n, p, `割高。超過分の${f}を売却`, 'trim'));
      } else if (room > 0) {
        const k = strength(mkt.cheapP[s]), n = Math.floor(Math.min(k * cfg.coef[s] * acc.cash, room) / p);
        if (n) out.push(o('buy', s, n, p, `買い強度${(k * 100).toFixed(0)}%`, 'monthly'));
      }
    }
    return { action: out.length ? 'orders' : 'none', why: out.length ? '' : '今月は買い強度が足りず、動きなし', orders: out };
  }
  g.Rules = { DEFAULTS, kinko, core, deposit, strength };
  if (typeof module !== 'undefined') module.exports = g.Rules;
})(typeof window !== 'undefined' ? window : globalThis);
