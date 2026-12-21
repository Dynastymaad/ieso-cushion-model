"""Dec 21 2026: export cushion = how much Ontario's real-time exports were cut per 100 MW of bullish surprise
(load over IESO + wind under IESO) over the last 14 settled days (dates D-15 .. D-2), hours with bid gas use 55%+.
Why it matters (research/read_v6, Dec 21 2026): last winter exports did not flex (-4 MW per 100 MW in tight hours) and every surprise
landed on Ontario gas (RT-DA +$4.8 per 100 MW, spikes); from late Nov 2026 exports flex (+43 MW per 100) and absorb about half of each
surprise (RT-DA +$1.7 per 100 MW). Conflict hours with a negative read made money as half-size shorts only while the cushion was 25+:
Sep 2025-Dec 2026 +$122/MW, 80% win, 2 spike hours, worst day -$116/MW (without the condition: -$101/MW, 33 spike hours, worst day -$586)."""
import numpy as np, pandas as pd
import common as C
# Dec 21 2026: a 14-day measure is slow at a regime turn. Fast checks, tested in research/read_v6 (stepchange.py and follow-ups):
#  - 5-day cushion (D-6..D-2) must also be 15+: conflict shorts Sep 2025-Dec 2026 +$228/MW, 0 spike hours, worst day -$40 (14-day alone: +$122, 2, -$116)
#  - step-change brake: NY Zone A premium over our DA forecast up $5+ vs the week before AND exports ran 200+ MW above IESO's plan
#    yesterday HE1-8. On cushion-ON days those days had exports NOT cut (-640 MW vs +117) and more tight-hour spikes (1.50 vs 1.22 a day);
#    blocking them cost $46/MW of the $228.
#  - cold snap (forecast temperature 5 C+ below the week before): tight-hour spikes 2.57 vs 1.12 a day -> red banner only (blocking it cost $157).

def by_date(e, days=14, min_hours=60):
    """e: physics frame with date, he, gas_hat, gas_av, dem_fc, wind_fc, exp_exp. Returns {date: MW cut per 100 MW surprise}."""
    x = e[['date', 'he', 'gas_hat', 'gas_av', 'dem_fc', 'wind_fc', 'exp_exp']].copy()
    x = x.merge(C.actual_demand()[['date', 'he', 'ont_dem']], on=['date', 'he'], how='left').merge(C.fuel_actual()[['date', 'he', 'g_wind']], on=['date', 'he'], how='left')
    q = pd.read_csv(C.DATA / 'qc_flows.csv', usecols=['date', 'he', 'total_exp']); x = x.merge(q, on=['date', 'he'], how='left')
    x['eg'] = x.gas_hat / x.gas_av * 100; x['surp'] = (x.ont_dem - x.dem_fc) - (x.g_wind - x.wind_fc); x['d_exp'] = -(x.total_exp - x.exp_exp)
    k = x[(x.eg >= 55) & x.surp.notna() & x.d_exp.notna()].copy(); k['dt'] = pd.to_datetime(k.date)
    out = {}
    for d in sorted(e.date.unique()):
        D = pd.Timestamp(d); g = k[(k.dt <= D - pd.Timedelta(days=2)) & (k.dt > D - pd.Timedelta(days=2 + days))]
        out[d] = float(np.polyfit(g.surp.clip(-1500, 1500), g.d_exp.clip(-3000, 3000), 1)[0] * 100) if len(g) >= min_hours else np.nan
    return out


def _flows(e):
    q = pd.read_csv(C.DATA / 'qc_flows.csv', usecols=['date', 'he', 'total_exp'])
    try:   # today's hours from IESO's current-day report win over a partial day in qc_flows (never the other way round)
        t = pd.read_csv(C.DATA / 'exports_today.csv')
        for d, g in t.groupby('date'):
            if len(g) > (q.date == d).sum(): q = pd.concat([q[q.date != d], g[['date', 'he', 'total_exp']]])
    except Exception: pass
    return q

def signals(e):
    """Per date: c14 (14-day cushion), c5 (5-day), d_ny, xdev_y, d_t, brake, cold. Everything known at the bid."""
    x = e[['date', 'he', 'gas_hat', 'gas_av', 'dem_fc', 'wind_fc', 'exp_exp', 'ny_pull', 't_fc']].copy()
    x = x.merge(C.actual_demand()[['date', 'he', 'ont_dem']], on=['date', 'he'], how='left').merge(C.fuel_actual()[['date', 'he', 'g_wind']], on=['date', 'he'], how='left')
    x = x.merge(_flows(e), on=['date', 'he'], how='left')
    x['eg'] = x.gas_hat / x.gas_av * 100; x['surp'] = (x.ont_dem - x.dem_fc) - (x.g_wind - x.wind_fc); x['d_exp'] = -(x.total_exp - x.exp_exp); x['xdev'] = x.total_exp - x.exp_exp
    k = x[(x.eg >= 55) & x.surp.notna() & x.d_exp.notna()].copy(); k['dt'] = pd.to_datetime(k.date)
    day = x.groupby('date').agg(ny=('ny_pull', 'mean'), tfc=('t_fc', 'mean'))
    m8 = x[x.he.between(1, 8)].groupby('date').xdev.agg(['mean', 'count']); day = day.join(m8['mean'].where(m8['count'] == 8).rename('xm'))   # all 8 hours or nothing
    day.index = pd.to_datetime(day.index); day = day.asfreq('D')
    # Dec 21 2026 fix: the live frame has no rows for the bidding day itself (D-1), so its HE1-8 exports-vs-plan was never computed live.
    # Fill any date without it the way the frame builds its export plan: 14-day same-hour median of actual net flow through that date - 2.
    try:
        ia = pd.read_csv(C.DATA / 'intertie_actual.csv', usecols=['date', 'he', 'tot_flow']); fl = _flows(e)
        for d in day.index[day.xm.isna()][-3:]:
            ds = d.strftime('%Y-%m-%d'); lo = (d - pd.Timedelta(days=16)).strftime('%Y-%m-%d'); c2 = (d - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
            plan = ia[(ia.date <= c2) & (ia.date > lo)].groupby('he').tot_flow.median()
            t = fl[(fl.date == ds) & fl.he.between(1, 8)].set_index('he').total_exp
            if len(t) == 8 and plan.reindex(t.index).notna().all(): day.loc[d, 'xm'] = float((t - plan.reindex(t.index)).mean())
    except Exception as ex: print('exports-vs-plan fill skipped:', ex)
    wk = lambda s: s.shift(2).rolling(7, min_periods=3).mean()
    out = pd.DataFrame(index=day.index); out['d_ny'] = day.ny - wk(day.ny); out['xdev_y'] = day.xm.shift(1); out['d_t'] = day.tfc - wk(day.tfc)
    def cush(D, n, mh):
        g = k[(k.dt <= D - pd.Timedelta(days=2)) & (k.dt > D - pd.Timedelta(days=2 + n))]
        return float(np.polyfit(g.surp.clip(-1500, 1500), g.d_exp.clip(-3000, 3000), 1)[0] * 100) if len(g) >= mh else np.nan
    out['c14'] = [cush(D, 14, 60) for D in out.index]; out['c5'] = [cush(D, 5, 20) for D in out.index]
    out['brake'] = (out.d_ny >= 5) & (out.xdev_y >= 200); out['cold'] = out.d_t <= -5
    out.index = out.index.strftime('%Y-%m-%d'); return out
