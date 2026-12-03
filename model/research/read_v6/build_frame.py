"""read_v6 master frame. One row per (date D, HE). Every feature is something known at the D-1 bid (10:00 EST deadline).
Rule for anything learned from outcomes (errors, recent prices, flows): only days <= D-2 enter (D-1's own RT is not complete at the bid).
Columns starting with 'y_' are realized outcomes (targets / diagnostics only, never features)."""
import pandas as pd, numpy as np, holidays

IN = 'in/'
def lag_days(s, n):  # shift a date-string series forward by n days
    return (pd.to_datetime(s) + pd.Timedelta(days=n)).dt.strftime('%Y-%m-%d')

def roll_by_he(df, col, days, stat='mean', lag=2, name=None):
    """per HE, rolling stat over the `days` calendar days ending D-lag (inclusive)."""
    p = df.pivot_table(index='date', columns='he', values=col); p.index = pd.to_datetime(p.index)
    p = p.reindex(pd.date_range(p.index.min(), p.index.max() + pd.Timedelta(days=lag)))
    r = getattr(p.rolling(f'{days}D', min_periods=max(2, days // 3)), stat)()
    r = r.shift(lag)                                   # value for D uses days up to D-lag
    s = r.stack(future_stack=True).rename(name or f'{col}_{stat}{days}').reset_index()
    s.columns = ['date', 'he', s.columns[-1]]; s['date'] = s.date.dt.strftime('%Y-%m-%d'); s['he'] = s.he.astype(int)
    return s

def build(zone):
    h = pd.read_csv(IN + f'physics_history_{zone}.csv', low_memory=False)
    keep_in = ['date', 'he', 'dem_fc', 'lf_tesla', 'lf_meteologica', 'wind_fc', 'wf_meteologica', 'w_models', 'w_lo', 'w_hi', 'solar_fc', 'nuc_av', 'hyd_exp',
               'exp_exp', 'resid_fc', 'gas_hat', 'gas_av', 'pub_sp', 'priv_sp', 'head', 'g3', 'res3', 'w3', 'w_up', 'vs', 'ny', 'da_fc', 'wkend']
    bench = ['read', 'score', 'tier', 'side'] + [c for c in h if c.startswith('p_')]
    out = ['ont_dem', 'g_nuclear', 'g_gas', 'g_hydro', 'g_wind', 'g_solar', 'g_other', 'tot_flow', 'da', 'rt']
    d = h[keep_in + bench + out].rename(columns={c: 'y_' + c for c in out}).rename(columns={c: 'bm_' + c for c in bench})
    d['y_rd'] = d.y_rt - d.y_da
    # prices from the full price file (fills where the history lacks them)
    p = pd.read_csv(IN + 'prices.csv'); pz = p[p.zone == zone][['date', 'he', 'da', 'rt']]
    d = d.merge(pz.rename(columns={'da': 'pda', 'rt': 'prt'}), on=['date', 'he'], how='left')
    d['y_da'] = d.y_da.fillna(d.pda); d['y_rt'] = d.y_rt.fillna(d.prt); d['y_rd'] = d.y_rt - d.y_da; d = d.drop(columns=['pda', 'prt'])
    d['dt'] = pd.to_datetime(d.date); d['dow'] = d.dt.dt.dayofweek; d['month'] = d.dt.dt.month; d['doy'] = d.dt.dt.dayofyear
    # ---------------- calendar
    ca, us = holidays.Canada(prov='ON', years=[2025, 2026, 2027]), holidays.US(years=[2025, 2026, 2027])
    d['hol_on'] = d.dt.map(lambda x: x in ca).astype(int); d['hol_us'] = d.dt.map(lambda x: x in us).astype(int)
    d['hol_adj'] = (d.dt - pd.Timedelta(days=1)).map(lambda x: x in ca or x in us).astype(int) | (d.dt + pd.Timedelta(days=1)).map(lambda x: x in ca or x in us).astype(int)
    d['blackfri'] = d.dt.map(lambda x: (x - pd.Timedelta(days=1)) in us and 'Thanksgiving' in us.get(x - pd.Timedelta(days=1), '')).astype(int)
    # ---------------- demand: gaps and IESO's own recent error (realized, lagged to D-2)
    d['gL_tesla'] = d.lf_tesla - d.dem_fc; d['gL_meteo'] = d.lf_meteologica - d.dem_fc
    d['gL_best'] = d.gL_meteo.fillna(d.gL_tesla)
    d['L_err_ieso'] = d.y_ont_dem - d.dem_fc; d['L_err_tesla'] = d.y_ont_dem - d.lf_tesla; d['L_err_meteo'] = d.y_ont_dem - d.lf_meteologica
    for c in ['L_err_ieso', 'L_err_tesla', 'L_err_meteo']:
        for n in (7, 21):
            d = d.merge(roll_by_he(d, c, n, 'mean', name=f'{c}_b{n}'), on=['date', 'he'], how='left')
            d = d.merge(roll_by_he(d.assign(**{c: d[c].abs()}), c, n, 'mean', name=f'{c}_mae{n}'), on=['date', 'he'], how='left')
    d['tesla_edge21'] = d.L_err_ieso_mae21 - d.L_err_tesla_mae21          # + = Tesla has beaten IESO lately in this hour
    d['meteo_edge21'] = d.L_err_ieso_mae21 - d.L_err_meteo_mae21
    d['L_vendor_spread'] = (d.lf_tesla - d.lf_meteologica).abs()
    # ---------------- wind
    d['gW_meteo'] = d.wind_fc - d.wf_meteologica; d['gW_models'] = d.wind_fc - d.w_models
    d['gW_best'] = d.gW_meteo.fillna(d.gW_models)
    d['w_range'] = d.w_hi - d.w_lo; d['w_low_gap'] = d.wind_fc - d.w_lo; d['w_high_gap'] = d.w_hi - d.wind_fc
    d['W_err_ieso'] = d.wind_fc - d.y_g_wind; d['W_err_meteo'] = d.wf_meteologica - d.y_g_wind
    for c in ['W_err_ieso', 'W_err_meteo']:
        for n in (7, 21):
            d = d.merge(roll_by_he(d, c, n, 'mean', name=f'{c}_b{n}'), on=['date', 'he'], how='left')
            d = d.merge(roll_by_he(d.assign(**{c: d[c].abs()}), c, n, 'mean', name=f'{c}_mae{n}'), on=['date', 'he'], how='left')
    d['meteoW_edge21'] = d.W_err_ieso_mae21 - d.W_err_meteo_mae21
    g = d.groupby('date')
    d['w_next3'] = g.wind_fc.shift(-3) - d.wind_fc; d['dem_ramp1'] = d.dem_fc - g.dem_fc.shift(1); d['dem_next1'] = g.dem_fc.shift(-1) - d.dem_fc
    # ---------------- solar
    d['S_err_ieso'] = d.y_g_solar - d.solar_fc
    d = d.merge(roll_by_he(d, 'S_err_ieso', 7, 'mean', name='S_err_b7'), on=['date', 'he'], how='left')
    # ---------------- supply: IESO plan vs what is out now, returns assumed, recent trips, post-bid surprises lately
    of = pd.read_csv(IN + 'outage_features.csv')
    d = d.merge(of[['date', 'he', 'out_bid', 'gas_bid', 'nuc_bid', 'hyd_bid', 'out_d1_now', 'ret_assumed', 'trips_d1']], on=['date', 'he'], how='left')
    of2 = of[['date', 'he', 'add_after', 'gas_add']].copy()
    for c, n in (('add_after', 7), ('add_after', 21), ('gas_add', 14)):
        d = d.merge(roll_by_he(of2, c, n, 'mean', name=f'{c}_m{n}'), on=['date', 'he'], how='left')
    d['y_add_after'] = d.merge(of[['date', 'he', 'add_after']], on=['date', 'he'], how='left').add_after.values
    d['nuc_slip'] = d.nuc_av - d.merge(roll_by_he(d, 'y_g_nuclear', 2, 'max', name='nuc_run'), on=['date', 'he'], how='left').nuc_run.values  # plan - recent running (D-2)
    # ---------------- stack position
    d['inv_sp'] = 1000 / d.pub_sp.clip(lower=300); d['inv_head'] = 1000 / d['head'].clip(lower=1000)
    d['sp_rank_d'] = d.groupby('date').pub_sp.rank()                     # tightest hours of the day
    d['sp_min_day'] = d.groupby('date').pub_sp.transform('min')
    # ---------------- interchange: limits (known at bid), cuts vs own 28-day history, prices next door, actual flows lagged
    L = pd.read_csv(IN + 'limits_at_bid.csv')
    for c in ['exp_cap', 'imp_cap', 'exp_ny', 'imp_ny', 'exp_mi', 'imp_mi', 'exp_pq', 'imp_pq']:
        L = L.merge(roll_by_he(L, c, 28, 'median', lag=1, name=c + '_med'), on=['date', 'he'], how='left')   # limits for D-1 are public at D-1's bid
        L[c + '_cut'] = L[c + '_med'] - L[c]
    d = d.merge(L[['date', 'he'] + [c for c in L if c.endswith('_cap') or c.endswith('_cut') or c in ('exp_ny', 'imp_ny', 'imp_pq', 'imp_mi')]], on=['date', 'he'], how='left')
    xh = pd.read_csv(IN + 'export_hat.csv').drop_duplicates(['date', 'he'], keep='last')
    d = d.merge(xh[['date', 'he', 'exp_hat', 'spr']], on=['date', 'he'], how='left')
    d['exp_hat_vs_med'] = d.exp_hat - d.exp_exp
    ia = pd.read_csv(IN + 'intertie_actual.csv')
    for c, n in (('tot_flow', 7), ('ny_flow', 7)):
        d = d.merge(roll_by_he(ia, c, n, 'mean', name=f'{c}_m{n}'), on=['date', 'he'], how='left')
    d['flow_vs_assumed7'] = d.tot_flow_m7 - d.exp_exp                    # how far real flows have run from the median assumption lately
    q = pd.read_csv(IN + 'qc_flows.csv'); fc = [c for c in q if c.endswith('_flow')]; q['pq_flow'] = q[fc].sum(axis=1)
    d = d.merge(roll_by_he(q, 'pq_flow', 7, 'mean', name='pq_flow_m7'), on=['date', 'he'], how='left')
    s = pd.read_csv(IN + 'da_schedules.csv'); s['date'] = lag_days(s.date, 1)   # D-1's DA schedule is public at D's bid
    d = d.merge(s.rename(columns={'hydro_sch': 'hyd_sch_d1', 'da_net_exp': 'exp_sch_d1'}), on=['date', 'he'], how='left')
    d['exp_sch_d1_vs_med'] = d.exp_sch_d1 - d.exp_exp
    # ---------------- fuel and neighbours' prices (forward settles struck <= D-2)
    f = pd.read_csv(IN + 'fwd_daily_ontario.csv', parse_dates=['EffectiveDate', 'Strip'])
    def asof(code, node):
        g_ = f[(f.ExchangeCode == code) & (f.NodeName == node) & (f.Strip > f.EffectiveDate)].sort_values('EffectiveDate')
        out = {}
        for D in d.date.unique():
            Dt = pd.Timestamp(D); x = g_[(g_.Strip == Dt) & (g_.EffectiveDate <= Dt - pd.Timedelta(days=2))]
            out[D] = x.Price.iloc[-1] if len(x) else np.nan
        return d.date.map(out)
    d['dawn'] = asof('CVX', 'Dawn Ontario'); d['pjm_w'] = asof('PDA', 'WESTERN HUB'); d['on_fwd_on'] = asof('XDE', 'Ontario Hub')
    fx = pd.read_csv(IN + 'fx_usdcad.csv', parse_dates=['Date']).sort_values('Date')
    k = pd.DataFrame({'dt': pd.to_datetime(sorted(d.date.unique()))}); k['cut'] = k.dt - pd.Timedelta(days=2)
    k = pd.merge_asof(k, fx.rename(columns={'Date': 'cut'}), on='cut'); d['fx'] = d.dt.map(dict(zip(k.dt, k.Rate)))
    d['pjm_cad_vs_da'] = d.pjm_w * d.fx - d.da_fc
    d['dawn_chg'] = d.dawn / d.groupby('he').dawn.shift(7) - 1
    # ---------------- recent market behaviour (realized RT-DA, lagged to D-2)
    rp = pz.copy(); rp['rd'] = rp.rt - rp.da; rp['rtmax'] = rp.rt
    for n in (7, 14, 28):
        d = d.merge(roll_by_he(rp, 'rd', n, 'mean', name=f'rd_m{n}'), on=['date', 'he'], how='left')
    d = d.merge(roll_by_he(rp, 'rd', 14, 'median', name='rd_med14'), on=['date', 'he'], how='left')
    d = d.merge(roll_by_he(rp, 'rd', 28, 'std', name='rd_sd28'), on=['date', 'he'], how='left')
    rp['spk'] = (rp.rd > 50).astype(float); d = d.merge(roll_by_he(rp, 'spk', 28, 'mean', name='spike_rate28'), on=['date', 'he'], how='left')
    dd = rp.groupby('date').agg(rd_day=('rd', 'mean'), rt_max=('rt', 'max')).reset_index(); dd['date'] = lag_days(dd.date, 2)
    d = d.merge(dd.rename(columns={'rd_day': 'rd_dayD2', 'rt_max': 'rtmax_D2'}), on='date', how='left')
    da_l = pz[['date', 'he', 'da']].copy(); da_l['date'] = lag_days(da_l.date, 1)   # D-1's DA clear is public at D's bid
    d = d.merge(da_l.rename(columns={'da': 'da_d1'}), on=['date', 'he'], how='left'); d['dafc_vs_d1'] = d.da_fc - d.da_d1
    # ---------------- weather (Open-Meteo run issued 2 days before the hour, bid-safe), change vs actual 2 days earlier
    w = pd.read_csv(IN + 'wx_hourly.csv')[['date', 'he', 't_fc', 'feel_fc', 'cc_fc', 'ws_fc', 't_act']]
    w2 = w[['date', 'he', 't_act']].copy(); w2['date'] = lag_days(w2.date, 2)
    d = d.merge(w.drop(columns='t_act'), on=['date', 'he'], how='left').merge(w2.rename(columns={'t_act': 't_act_d2'}), on=['date', 'he'], how='left')
    d['t_chg2'] = d.t_fc - d.t_act_d2; d['hdd'] = np.clip(59 - d.t_fc, 0, None); d['cdd'] = np.clip(d.feel_fc - 68, 0, None)
    # ---------------- realized surprises (targets for the physics stage)
    d['y_netload_surp'] = (d.y_ont_dem - d.dem_fc) + (d.wind_fc - d.y_g_wind) + (d.solar_fc - d.y_g_solar)
    d['y_exp_surp'] = d.y_tot_flow - d.exp_exp
    d['y_nuc_surp'] = d.nuc_av - d.y_g_nuclear
    d = d.rename(columns={c: 'y_' + c for c in ['L_err_ieso', 'L_err_tesla', 'L_err_meteo', 'W_err_ieso', 'W_err_meteo', 'S_err_ieso']})   # same-day realized errors: never features
    d['zone'] = zone
    return d.drop(columns=['dt']).sort_values(['date', 'he']).reset_index(drop=True)

if __name__ == '__main__':
    for z in ('EAST', 'OTTAWA'):
        x = build(z); x.to_pickle(f"frame_{z}.pkl"); print(z, x.shape, x.date.min(), x.date.max(), 'target n', x.y_rd.notna().sum())
