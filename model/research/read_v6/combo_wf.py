"""Three rule changes on top of the current A/B calls, true walk-forward (Dec 3 2026).
  R1 import pull : NY day-ahead (C$) at least $t below our DA forecast -> short that hour (a long is dropped, a no-trade becomes a short)
  R2 mild evening: evening longs (HE16-22) dropped when the evening is only mildly tight at the bid: 0 < need <= N MWh,
                   need = sum over HE16-22 of max(0, 3,000 - public spare at the bid)
  R3 two-peak    : evening longs dropped when the morning is also tight at the bid (any HE6-10 with public spare < 3,000)
Each delivery day D: the combination (t, N, R3 on/off, every rule may be off) is the one that would have added the most P&L over the days
<= D-2 (expanding window = primary; trailing 120 days = secondary, both stated before running). Needs 45 days of history.
Baseline = the current model's A/B calls as it runs today (walk-forward history). 15 MW per hour, P&L = side x 15 x (RT - DA)."""
import pandas as pd, numpy as np, itertools, sys
pd.set_option('display.width', 250)
END = '2026-12-01'
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= END)][['date', 'he', 'y_rd', 'bm_tier', 'bm_side', 'spr', 'pub_sp']].copy(); d['zone'] = z; R.append(d)
r = pd.concat(R, ignore_index=True)
r['s0'] = np.where(r.bm_tier.isin(['A', 'B']), r.bm_side, 0).astype(float)
# day-level bid-time context from the public spare (province-wide; same for both zones)
e = pd.read_pickle('frame_EAST.pkl'); e = e[e.date <= END]
need = e[e.he.between(16, 22)].assign(x=lambda x: (3000 - x.pub_sp).clip(lower=0)).groupby('date').x.sum().rename('need')
morn = e[e.he.between(6, 10)].groupby('date').pub_sp.min().lt(3000).rename('morn_tight')
r = r.merge(need, on='date', how='left').merge(morn, on='date', how='left')
r['eve_long'] = (r.s0 > 0) & r.he.between(16, 22)
T1 = [None, 5, 10, 15, 20, 25, 30]; T2 = [None, 500, 1000, 1500, 2000]; T3 = [False, True]
combos = list(itertools.product(T1, T2, T3))
def apply(x, t1, t2, t3):
    s = x.s0.values.copy()
    if t2 is not None: s[(x.eve_long & (x.need > 0) & (x.need <= t2)).values] = 0
    if t3: s[(x.eve_long & x.morn_tight.fillna(False)).values] = 0
    if t1 is not None: s[(x.spr <= -t1).fillna(False).values] = -1
    return s
days = sorted(r.date.unique()); di = {d: i for i, d in enumerate(days)}
P = np.zeros((len(combos), len(days)))
for k, c in enumerate(combos):
    pl = apply(r, *c) * 15 * r.y_rd.values
    P[k] = pd.Series(pl).groupby(r.date.values).sum().reindex(days).values
base = P[combos.index((None, None, False))]
def walk(window):
    pick, out = {}, np.full(len(days), np.nan)
    for i, D in enumerate(days):
        cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); j = np.searchsorted(days, cut, side='right')   # days <= D-2
        lo = 0 if window is None else np.searchsorted(days, (pd.Timestamp(D) - pd.Timedelta(days=window)).strftime('%Y-%m-%d'))
        if j - 0 < 45: continue
        g = P[:, lo:j].sum(axis=1); k = int(np.argmax(g)); pick[D] = combos[k]; out[i] = P[k, i]
    return pick, out
def card(pl, lab, mask):
    d = pd.Series(pl, index=days)[mask].dropna(); w, l = d[d > 0], d[d < 0]; m = d.groupby(d.index.str[:7]).sum()
    return dict(rule=lab, days=len(d), total=round(d.sum()), win_day=round(w.mean()), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2),
                worst=round(d.min()), worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()), months_up=f'{int((m > 0).sum())}/{len(m)}')
if __name__ == '__main__':
    res = {}
    for name, win in (('expanding (primary)', None), ('trailing 120 days (secondary)', 120)):
        pick, out = walk(win); res[name] = (pick, out)
    D0 = min(res['expanding (primary)'][0]); live = [d for d in days]
    for per, a, b in (('FULL walk-forward period', D0, END), ('LAST 60 DAYS', (pd.Timestamp(END) - pd.Timedelta(days=59)).strftime('%Y-%m-%d'), END), ('LIVE period', '2026-11-02', END)):
        mask = np.array([(a <= d <= b) for d in days]); rows = [card(base, 'current calls', mask)]
        for name, (pick, out) in res.items(): rows.append(card(out, f'with rules, {name}', mask))
        print(f'\n=== {per}: {a} .. {b} ==='); print(pd.DataFrame(rows).to_string(index=False))
    for name, (pick, out) in res.items():
        pk = pd.Series(pick); print(f'\n{name}: what the walk-forward switched on, by month (R1 threshold / R2 cap / R3)')
        print(pk.groupby(pk.index.str[:7]).agg(lambda v: v.value_counts().index[0]).to_string())
    pd.DataFrame({'date': days, 'current': base, 'rules_expanding': res['expanding (primary)'][1], 'rules_trailing120': res['trailing 120 days (secondary)'][1]}).to_csv('out_combo_daily.csv', index=False)
