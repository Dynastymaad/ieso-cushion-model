"""Independent re-check (different code path: raw CSVs, plain loops) of the numbers reported Dec 3 2026."""
import pandas as pd, numpy as np
ok = lambda c, msg: print(('OK   ' if c else 'FAIL ') + msg)
# raw inputs, not the frames
ph = {z: pd.read_csv(f'in/physics_history_{z}.csv', low_memory=False)[['date', 'he', 'tier', 'side']] for z in ('EAST', 'OTTAWA')}
p = pd.read_csv('in/prices.csv'); xh = pd.read_csv('in/export_hat.csv').drop_duplicates(['date', 'he'], keep='last')[['date', 'he', 'spr']]
rows = []
for z, h in ph.items():
    x = h.merge(p[p.zone == z][['date', 'he', 'da', 'rt']], on=['date', 'he']).merge(xh, on=['date', 'he'], how='left')
    x = x[(x.date <= '2026-12-01') & x.da.notna() & x.rt.notna()]; x['zone'] = z; rows.append(x)
r = pd.concat(rows, ignore_index=True); r['s0'] = np.where(r.tier.isin(['A', 'B']), r.side, 0); r['rd'] = r.rt - r.da
# 1) baseline total over the walk-forward window
w = r[r.date >= '2025-10-24']; base = (15 * w.s0 * w.rd).sum()
print(f'1) current calls Oct 24 2025 - Dec 1 2026: ${base:,.0f}'); ok(abs(base - 1372452) < 5, 'matches the reported $1,372,452')
# 2) import-pull walk-forward, re-implemented with plain loops
days = sorted(r.date.unique()); TH = [None, 5, 10, 15, 20, 25, 30]
gain_by_day = {t: {} for t in TH[1:]}
for D, g in r.groupby('date'):
    for t in TH[1:]:
        s1 = np.where(g.spr <= -t, -1, g.s0); gain_by_day[t][D] = float((15 * (s1 - g.s0) * g.rd).sum())
tot_gain = 0.0; n_on = 0; last60 = 0.0
for i, D in enumerate(days):
    hist = [d for d in days if d <= (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')]
    if len(hist) < 45: continue
    best, bv = None, 0.0
    for t in TH[1:]:
        v = sum(gain_by_day[t][d] for d in hist)
        if v > bv: best, bv = t, v
    if best is not None: tot_gain += gain_by_day[best][D]; n_on += 1; last60 += gain_by_day[best][D] if D >= '2026-10-03' else 0
print(f'2) import pull, plain-loop walk-forward: gain ${tot_gain:+,.0f} (rule on {n_on} days), last 60 days ${last60:+,.0f}')
ok(abs(tot_gain - 148313) < 5, 'matches the reported +$148,313'); ok(abs(last60 - (-1848)) < 5, 'matches the reported -$1,848 for the last 60 days')
# 3) decomposition adds up and the basis total
q = p.pivot_table(index=['date', 'he'], columns='zone', values=['da', 'rt']); q.columns = [f'{a}_{b}' for a, b in q.columns]; q = q.reset_index()
tot = basis = 0.0
for z in ('EAST', 'OTTAWA'):
    x = r[(r.zone == z) & (r.s0 != 0)].merge(q, on=['date', 'he']); b = (x[f'rt_{z}'] - x.rt_ONTARIO) - (x[f'da_{z}'] - x.da_ONTARIO)
    tot += (15 * x.s0 * x.rd).sum(); basis += (15 * x.s0 * b).sum()
print(f'3) all A/B calls Sep 8 2025 - Dec 1 2026: ${tot:,.0f}, hub-basis part ${basis:,.0f}'); ok(abs(tot - 1660310) < 5 and abs(basis - 121813) < 5, 'matches $1,660,310 / $121,813')
# 4) unplanned outages after the bid, second source (outage_features add_after instead of the fuel split)
of = pd.read_csv('in/outage_features.csv')[['date', 'he', 'add_after']]
e = r[r.zone == 'EAST'][['date', 'he', 'rd']].merge(of, on=['date', 'he'])
for lab, m in (('1,000+ MW added after the bid', e.add_after >= 1000), ('500-1,000', e.add_after.between(500, 999.99)), ('within +/-100', e.add_after.abs() <= 100), ('500+ came back early', e.add_after <= -500)):
    print(f'4) East RT-DA, {lab:<30}: mean {e[m].rd.mean():+.2f}, spikes >$50 {100 * (e[m].rd > 50).mean():.0f}% ({m.sum()} h)')
# 5) high predicted-risk days: tight-hour RT-DA, both hubs
pr = pd.read_csv('out4_prob.csv'); E = pd.read_pickle('frame_EAST.pkl')[['date', 'he', 'pub_sp']]
for z in ('EAST', 'OTTAWA'):
    x = r[r.zone == z].merge(pr, on='date').merge(E, on=['date', 'he']).dropna(subset=['p_big'])
    hi = x.p_big >= x.p_big.quantile(.8); t = x.pub_sp < 3000
    print(f'5) {z}: tight hours on the highest-risk fifth of days: RT-DA mean {x[hi & t].rd.mean():+.1f} ({(hi & t).sum()} h) vs tight hours other days {x[~hi & t].rd.mean():+.1f}')
# 6) battery rules never switched on in the primary combo: check the past gain of R2 (N=1000) and R3 on a few dates
need = E[E.he.between(16, 22)].assign(v=lambda d: (3000 - d.pub_sp).clip(lower=0)).groupby('date').v.sum()
morn = E[E.he.between(6, 10)].groupby('date').pub_sp.min().lt(3000)
r['need'] = r.date.map(need); r['morn'] = r.date.map(morn); ev = (r.s0 > 0) & r.he.between(16, 22)
g2 = (-(15 * r.s0 * r.rd)).where(ev & (r.need > 0) & (r.need <= 1000), 0).groupby(r.date).sum()
g3 = (-(15 * r.s0 * r.rd)).where(ev & r.morn.fillna(False), 0).groupby(r.date).sum()
for D in ('2026-03-01', '2026-06-01', '2026-09-01', '2026-11-01', '2026-12-01'):
    cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
    print(f'6) as of {D}: past gain of "skip mild-evening longs (<=1,000 MWh)" ${g2[g2.index <= cut].sum():+,.0f} | of "skip two-peak evening longs" ${g3[g3.index <= cut].sum():+,.0f}')
