"""Physics read (V5): expected RT-DA per hour from bid-time fundamentals, with a breakdown of what pushes it.
Ridge on standardized inputs, refit on the trailing 90 days of 2026 data through D-2. Display only - does not touch ladders.
Each piece = weight x (today's input - its 90-day average), so pieces + 'typical recent hour' = the read."""
import sys, json; sys.path.insert(0, 'model/research'); sys.path.insert(0, 'model')   # model/ first: research/ has its own true_tight.py
import pandas as pd, numpy as np
from sklearn.linear_model import Ridge
F = ['gL', 'gW', 'inv_sp', 'xL', 'xW', 'vs', 'rich', 'cheap', 'bias_L', 'bias_W', 'w3', 'g3', 'res3', 'gap_low_W', 'w_spread', 'ny_pull', 'pub_sp', 'wk', 'blk', 'qc_ovn']   # Dec 20 2026: + qc_ovn (qc_today.py)
GROUPS = {'Load gap': ['gL', 'xL', 'bias_L'], 'Wind gap': ['gW', 'xW', 'bias_W', 'gap_low_W', 'w_spread'], 'Spare': ['inv_sp', 'pub_sp'],
          'DA priced': ['vs', 'rich', 'cheap'], 'Ramps': ['w3', 'g3', 'res3'], 'NY pull': ['ny_pull'], 'Hour/weekend': ['wk', 'blk'], 'Québec': ['qc_ovn']}

USE_STAR = False   # Nov 1 2026: starred-forecast gaps tested worse with the live daily refit (E -$5.3k, O -$4.4k/MW Sep25-Oct26), so Meteo first, then Tesla / models median
EXP_FEAT = False   # Nov 5 2026 test: export shortfall (14-day-median exports minus modelled exports) as an extra read input
EXP_DYN = False   # Nov 5 2026 test: net exports from the export model (data/research/export_hat.csv) instead of the 14-day median, in gas need / spare / gas ramp
REAL_SP = False   # Nov 5 2026 test: spare from yesterday's DA export schedule + each hour's trailing-30-day gas miss (through D-2)
CUSHION_C2B = True   # Dec 21 2026: conflict hours with a negative read -> half-size B short while the 14-day export cushion is 25+ MW per 100 (East; export_cushion.py)
CUSHION_MIN = 25.0
NY_FX = True    # Nov 5 2026: NY DA converted to CAD (USD/CAD known D-1). Tested Sep25-Nov26: plan E +$1.1k, O +$4.2k/MW, better in all three periods, 14/15 months up
def star_sources(e):
    """Nov 1 2026: the forecast with the star (lowest mean abs miss over the 7 calendar days ending D-2, needs 3+ days),
    among those available for that day at the bid. Load: IESO / Tesla / Meteologica (Dynasty never reaches the Warehouse before
    the bid). Wind: IESO / Meteologica. Tested (research/star_gap_test.py): tiers A+B East -$3.0k, Ottawa +$4.3k vs Meteo-first
    over Sep 2025-Oct 2026, net +$1.3k/MW. Returns per-date dict {date: (load_src, wind_src)}."""
    import common as C
    a = C.actual_demand()[['date', 'he', 'ont_dem']]; f = C.fuel_actual()[['date', 'he', 'g_wind']]
    x = e[['date', 'he', 'dem_fc', 'lf_tesla', 'lf_meteologica', 'wind_fc', 'wf_meteologica']].merge(a, on=['date', 'he'], how='left').merge(f, on=['date', 'he'], how='left')
    def best(act, srcs):
        d = pd.DataFrame({k: (x[c] - x[act]).abs().groupby(x.date).mean() for k, c in srcs.items()}); d.index = pd.to_datetime(d.index); d = d.asfreq('D')
        r = d.rolling('7D', min_periods=3).mean(); r.index = r.index + pd.Timedelta(days=2); return r
    rl = best('ont_dem', {'IESO': 'dem_fc', 'Tesla': 'lf_tesla', 'Meteo': 'lf_meteologica'}); rw = best('g_wind', {'IESO': 'wind_fc', 'Meteo': 'wf_meteologica'})
    av = x.groupby('date').agg(Tesla=('lf_tesla', lambda s: s.notna().any()), MeteoL=('lf_meteologica', lambda s: s.notna().any()), MeteoW=('wf_meteologica', lambda s: s.notna().any()))
    out = {}
    for d, r in av.iterrows():
        t = pd.Timestamp(d); L = W = None
        if t in rl.index:
            ok = {k: v for k, v in rl.loc[t].items() if pd.notna(v) and (k == 'IESO' or (k == 'Tesla' and r.Tesla) or (k == 'Meteo' and r.MeteoL))}
            L = min(ok, key=ok.get) if ok else None
        if t in rw.index:
            ok = {k: v for k, v in rw.loc[t].items() if pd.notna(v) and (k == 'IESO' or (k == 'Meteo' and r.MeteoW))}
            W = min(ok, key=ok.get) if ok else None
        out[d] = (L, W)
    return out

def prep(e, bias):
    e = e.merge(bias, on=['date', 'he'], how='left').sort_values(['date', 'he']).reset_index(drop=True)
    nw = [c for c in e if c.startswith('wf_') and c != 'wf_meteologica']
    gL0 = (e.lf_meteologica - e.dem_fc).fillna(e.lf_tesla - e.dem_fc).fillna(0)                      # fallback: Meteo first, then Tesla
    gW0 = (e.wind_fc - e.wf_meteologica).fillna(e.wind_fc - e.w_models).fillna(0)                     # fallback: Meteo, then models median
    st = star_sources(e); e['load_src'] = e.date.map(lambda d: st.get(d, (None, None))[0]); e['wind_src'] = e.date.map(lambda d: st.get(d, (None, None))[1])
    lval = np.select([e.load_src == 'IESO', e.load_src == 'Tesla', e.load_src == 'Meteo'], [0.0, e.lf_tesla - e.dem_fc, e.lf_meteologica - e.dem_fc], np.nan)
    wval = np.select([e.wind_src == 'IESO', e.wind_src == 'Meteo'], [0.0, e.wind_fc - e.wf_meteologica], np.nan)
    e['gL'] = pd.Series(lval, index=e.index).fillna(gL0); e['gW'] = pd.Series(wval, index=e.index).fillna(gW0)
    if not USE_STAR: e['gL'], e['gW'] = gL0, gW0   # gap vs IESO from the starred forecast
    # Dec 20 2026: Quebec overnight exports. Bid-day (D-1) HE1-6 Ontario->Quebec export schedule, applied to HE1-6 and HE23-24 of D
    # (centred at 1,000 MW). Tested walk-forward in research/read_v6/variants_test3.py; data/qc_ovn.csv from model/qc_today.py.
    try:
        import common as C
        q = pd.read_csv(C.DATA / 'qc_ovn.csv'); qm = dict(zip(q.date, q.qc_ovn_mw))
        prev = (pd.to_datetime(e.date) - pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d'); e['qc_y'] = prev.map(qm).astype(float)
    except Exception: e['qc_y'] = np.nan
    e['qc_ovn'] = np.where(e.he.isin([1, 2, 3, 4, 5, 6, 23, 24]), e.qc_y - 1000, 0.0)
    e['gap_low_W'] = e.wind_fc - e[nw].min(axis=1)
    e['w_up'] = e[nw].max(axis=1) - e.wind_fc                     # Nov 1 2026: highest of 9 weather models above IESO wind = wind that could still show up
    try:   # Nov 5 2026: export shortfall for the card (usual 14-day-median exports minus modelled exports, MW)
        import common as C
        xh = pd.read_csv(C.DATA / 'export_hat.csv', usecols=['date', 'he', 'exp_hat']).drop_duplicates(['date', 'he'], keep='last')
        e = e.drop(columns=[c for c in ('exp_hat',) if c in e.columns]).merge(xh, on=['date', 'he'], how='left'); e['xshort'] = e.exp_exp - e.exp_hat
    except Exception as ex: print('export shortfall skipped:', ex); e['xshort'] = np.nan
    try:   # Nov 5 2026: temperature swing for the card, MW from the tested season x time-of-day conversion (temp_conv.py; heating below 15 C, cooling on feels-like above 20 C)
        import temp_conv as TC
        tm = TC.mw_table()[['date', 'he', 'tmw', 't_fc']]
        e = e.drop(columns=[c for c in ('t_fc', 'tmw', 'tswing') if c in e.columns]).merge(tm, on=['date', 'he'], how='left'); e['tswing'] = e.tmw
    except Exception as ex: print('temperature swing skipped:', ex); e['tswing'] = np.nan; e['t_fc'] = np.nan
    if EXP_FEAT:
        import common as C
        e['xshort_f'] = e.xshort.fillna(0) / 1000
        if 'xshort_f' not in F: F.append('xshort_f'); GROUPS['NY pull'] = GROUPS['NY pull'] + ['xshort_f']
    if EXP_DYN:
        import common as C
        adj = (-e.xshort).fillna(0)   # modelled minus usual exports
        e['gas_hat'] = e.gas_hat + adj; e['pub_sp'] = e.pub_sp - adj
        e = e.sort_values(['date', 'he']).reset_index(drop=True); e['g3'] = e.groupby('date').gas_hat.diff(3).fillna(0)
    if REAL_SP:
        import signals_v2 as SV
        sc = SV.schedules()[['date', 'he', 'da_net_exp']].copy(); sc['date'] = (pd.to_datetime(sc.date) + pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')
        e = e.merge(sc.rename(columns={'da_net_exp': 'exp_d1'}), on=['date', 'he'], how='left')
        gh = e.gas_hat - e.exp_exp.fillna(0) + e.exp_d1.fillna(e.exp_exp.fillna(0))
        import common as C
        fa = C.fuel_actual()[['date', 'he', 'g_gas']]; fa['date'] = fa.date.astype(str)
        ga = e[['date', 'he']].merge(fa, on=['date', 'he'], how='left').g_gas.values   # actual gas output; only days through D-2 enter the correction (shift 2 below)
        m = pd.DataFrame({'date': e.date, 'he': e.he, 'miss': ga - gh.values}).pivot_table(index='date', columns='he', values='miss').sort_index()
        m = m.reindex(pd.date_range(m.index.min(), m.index.max()).strftime('%Y-%m-%d'))
        corr = m.shift(2).rolling(30, min_periods=10).mean().stack().rename('corr').reset_index().rename(columns={'level_0': 'date'})
        e = e.merge(corr, on=['date', 'he'], how='left')
        e['pub_sp'] = e.pub_sp + (e.gas_hat - gh) - e['corr'].fillna(0)
    e['inv_sp'] = 1000 / e.pub_sp.clip(lower=500); e['rich'] = (e.vs - 18).clip(lower=0); e['cheap'] = (-5 - e.vs).clip(lower=0)
    if NY_FX:   # Nov 5 2026 test: NYISO clears in USD, Ontario in CAD -- put NY in CAD at the last USD/CAD known before the bid (D-1 or earlier)
        import common as C
        fx = pd.read_csv(C.CACHE / 'fx_usdcad.csv', parse_dates=['Date']).sort_values('Date')
        k = pd.DataFrame({'date': pd.to_datetime(e.date.unique())}).sort_values('date'); k['cut'] = k.date - pd.Timedelta(days=1)
        k = pd.merge_asof(k, fx.rename(columns={'Date': 'cut'}), on='cut', direction='backward'); rate = dict(zip(k.date.dt.strftime('%Y-%m-%d'), k.Rate))
        e['nyA_da'] = e.nyA_da * e.date.map(rate).astype(float)
    e['ny_pull'] = e.nyA_da - e.p_da; e['wk'] = e.wkend.astype(float); e['blk'] = pd.cut(e.he, [0, 6, 8, 15, 19, 22, 24], labels=False).astype(float)
    for c in ['bias_L', 'bias_W', 'w3', 'g3', 'res3', 'gap_low_W', 'w_spread']: e[c] = e[c].fillna(0)   # ny_pull left blank when NY DA not loaded
    for c in ['pub_sp', 'inv_sp']: e[c] = e[c].fillna(e[c].median())
    e['xL'] = e.gL * e.inv_sp; e['xW'] = e.gW * e.inv_sp
    try:
        import export_cushion as XC
        sg = XC.signals(e)
        for a, b in (('cushion', 'c14'), ('cushion5', 'c5'), ('xbrake', 'brake'), ('xcold', 'cold'), ('x_dny', 'd_ny'), ('x_dev', 'xdev_y')): e[a] = e.date.map(sg[b])
    except Exception as ex:
        print('export cushion skipped:', ex)
        for a in ('cushion', 'cushion5', 'xbrake', 'xcold', 'x_dny', 'x_dev'): e[a] = np.nan
    return e

def read(e, D):
    D = pd.Timestamp(D); cut = (D - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); lo = (D - pd.Timedelta(days=92)).strftime('%Y-%m-%d')
    tr = e[(e.date <= cut) & (e.date > lo) & e.rd.notna() & e.gas_hat.notna() & e.vs.notna()].dropna(subset=F)
    X = tr[F].values; mu, sd = X.mean(0), X.std(0) + 1e-9; m = Ridge(alpha=50).fit((X - mu) / sd, tr.rd.clip(-80, 150).values)
    t = e[e.date == D.strftime('%Y-%m-%d')].copy(); missing = [f for f in F if t[f].isna().any()]
    Xt = t[F].values.astype(float); Xt = np.where(np.isnan(Xt), mu, Xt)          # a missing input counts as 'typical' (adds nothing) and is flagged
    Z = (Xt - mu) / sd; C = Z * m.coef_
    out = []
    for i, (_, r) in enumerate(t.iterrows()):
        pieces = {g: round(float(sum(C[i][F.index(f)] for f in fs)), 1) for g, fs in GROUPS.items()}
        out.append(dict(he=int(r.he), read=round(float(m.intercept_ + C[i].sum()), 1), base=round(float(m.intercept_), 1), pieces=pieces,
                        inputs=dict(load_gap=round(r.gL), wind_gap=round(r.gW), load_src=r.load_src if isinstance(r.load_src, str) else None, w_up=None if pd.isna(r.w_up) else round(r.w_up), wind_src=r.wind_src if isinstance(r.wind_src, str) else None, wind_fc=None if pd.isna(r.wind_fc) else round(r.wind_fc), pub_sp=round(r.pub_sp), vs=round(r.vs, 1), w3=round(r.w3), g3=round(r.g3), ny=None if pd.isna(r.ny_pull) else round(r.ny_pull, 1), xs=None if pd.isna(getattr(r, 'xshort', np.nan)) else round(r.xshort), ts=None if pd.isna(getattr(r, 'tswing', np.nan)) else round(r.tswing), tc=None if pd.isna(getattr(r, 't_fc', np.nan)) else round(r.t_fc, 1), eg=None if pd.isna(r.gas_hat) or pd.isna(r.gas_av) or not r.gas_av else round(float(r.gas_hat / r.gas_av * 100), 1), cushion=None if pd.isna(getattr(r, 'cushion', np.nan)) else round(float(r.cushion), 1), cushion5=None if pd.isna(getattr(r, 'cushion5', np.nan)) else round(float(r.cushion5), 1), xbrake=bool(getattr(r, 'xbrake', False) == True), xcold=bool(getattr(r, 'xcold', False) == True), x_dny=None if pd.isna(getattr(r, 'x_dny', np.nan)) else round(float(r.x_dny), 1), x_dev=None if pd.isna(getattr(r, 'x_dev', np.nan)) else round(float(r.x_dev))),
                        da_fc=round(r.p_da, 1), rd=None if pd.isna(r.rd) else round(r.rd, 1)))
    return out, len(tr), missing

def ieso_bias(e):
    """IESO's own recent miss for the same hour (7-day mean, days <= D-2): load (actual - fc) and wind (fc - actual)."""
    import common as C
    a = C.actual_demand()[['date', 'he', 'ont_dem']]; f = C.fuel_actual()[['date', 'he', 'g_wind']]
    x = e[['date', 'he', 'dem_fc', 'wind_fc']].merge(a, on=['date', 'he'], how='left').merge(f, on=['date', 'he'], how='left')
    x['s_load'] = x.ont_dem - x.dem_fc; x['s_wind'] = x.wind_fc - x.g_wind; out = None
    for s, c in [('s_load', 'bias_L'), ('s_wind', 'bias_W')]:
        p = x.pivot_table(index='date', columns='he', values=s).sort_index(); p.index = pd.to_datetime(p.index)
        r = p.rolling('7D', min_periods=3).mean(); r.index = r.index + pd.Timedelta(days=2)
        b = r.stack().rename(c).reset_index(); b.columns = ['date', 'he', c]; b['date'] = b.date.dt.strftime('%Y-%m-%d'); b['he'] = b.he.astype(int)
        out = b if out is None else out.merge(b, on=['date', 'he'], how='outer')
    return out

def build(D, bundle=None):
    """Live: frame with the delivery day kept, p_da for D from the bundle when the frame lacks it."""
    import true_tight as T
    res = {'date': D, 'hubs': {}}
    for z in ('EAST', 'OTTAWA'):
        e = T.frame(z, D).sort_values(['date', 'he'])
        if bundle is not None and e.loc[e.date == D, 'p_da'].isna().all():
            H = {h['he']: h for h in bundle['hubs'][z]['hours']}; k = e.date == D; e.loc[k, 'p_da'] = e.loc[k, 'he'].map(lambda h: H.get(int(h), {}).get('p_da')).astype(float)
        e['vs'] = e.p_da - e.groupby('he').p_da.transform(lambda s: s.shift(1).rolling(14, min_periods=5).median())
        e['rd'] = e.rt - e.da
        if (e.date == D).sum() == 0: continue
        if z == 'EAST':
            try:
                import export_live as EL
                t = e[e.date == D][['date', 'he', 'p_da', 'exp_exp', 'wind_fc', 'dem_fc']].rename(columns={'p_da': 'da_fc'})
                EL.update(D, t)
            except Exception as ex: print('export model skipped:', ex)
        e = prep(e, ieso_bias(e))
        if z != 'EAST': e['cushion'] = np.nan; e['cushion5'] = np.nan; e['xbrake'] = np.nan; e['xcold'] = np.nan          # Dec 21 2026: cushion rules tested on East only
        rows, n, miss = read(e, D)
        res['hubs'][z] = dict(rows=rows, train_hours=n, missing=miss)
    return res

# ---------------- scorecard + tiers + log (Nov 1 2026; tested in research/manual_card.py + tier_test.py) ----------------
LOG = 'data/physics_read_log.csv'
def card_points(i):
    """Points a trader can add up by eye. Fixed from the physics, not fitted."""
    gL, gW, w3, sp, vs, ny = i['load_gap'], i['wind_gap'], i['w3'], i['pub_sp'], i['vs'], i['ny']
    L = 2 if gL >= 250 else 1 if gL >= 100 else -2 if gL <= -250 else -1 if gL <= -100 else 0
    W = 1 if gW >= 200 else -1 if gW <= -200 else 0
    m = 2 if sp is not None and sp < 2500 else 1
    R = -1 if w3 >= 300 else 1 if w3 <= -300 else 0
    P = -2 if vs is not None and vs >= 18 else -1 if vs is not None and vs >= 8 else 1 if vs is not None and vs <= -8 else 0
    N = 0 if ny is None else 1 if ny >= 10 else -1 if ny <= -10 else 0
    wu = i.get('w_up'); U = -1 if wu is not None and wu >= 800 else 0      # Nov 1 2026, tested Sep 2025-Oct 2026: E +$1.8k, O +$0.2k/MW, 12/14 and 9/14 months better
    xs = i.get('xs'); X = 0 if xs is None else -1 if xs >= 500 else 1 if xs <= -500 else 0   # Nov 5 2026: exports 500+ MW short of usual -> surplus stays home (tested Dec25-Nov26: E +$1.3k, O +$3.1k/MW, 9/12 months better both)
    ts = i.get('ts'); T = 0 if ts is None else 1 if ts >= 250 else -1 if ts <= -250 else 0   # Nov 5 2026: temperature swing vs 2 days ago in MW (temp_conv; tested Sep25-Sep26 vs no point: E +$3.1k, O +$3.0k/MW)
    pts = {'Load gap': L * m, 'Wind gap': W * m, 'Wind ramp': R, 'Wind upside': U, 'DA priced': P, 'NY pull': N, 'Exports': X, 'Temp swing': T}
    return sum(pts.values()), pts, m == 2

def tier_of(score, read):
    s = (score > 0) - (score < 0); r = (read > 0) - (read < 0)
    if abs(score) >= 3 and s == r: return 'A', s, ('Strong long' if s > 0 else 'Strong short') + ': card and physics agree'
    if abs(score) >= 3: return 'C', 0, 'Stand aside: card and physics disagree'
    if abs(read) >= 5: return 'B', r, ('Long' if r > 0 else 'Short') + ' on the physics read'
    return 'N', 0, 'Neutral: no tested edge'

SOFT_SP, SOFT_W = 5500, 2000
def annotate(x):
    """card, tier, action and the soft-system flag for one hour row (in place)."""
    sc, pts, thin = card_points(x['inputs']); t, side, act = tier_of(sc, x['read'])
    i = x['inputs']; soft = bool(side > 0 and t in ('A', 'B') and i.get('pub_sp') is not None and i['pub_sp'] > SOFT_SP and (i.get('wind_fc') or 0) > SOFT_W)
    # Nov 27 2026: evening longs (HE16-21) keep their tier but are labelled a spike bet. Backtest Jun 28 - Nov 27 2026 (East + Ottawa, A/B):
    # 378 such hours won only 38% of the time but averaged +$6.2/MWh (+$34.9k at 15 MW): 7 days won $5k+ (+$66.8k), 3 lost $5k+ (-$19.4k).
    # Half-sizing them cost $17.5k and did not change the worst days (those came from shorts on spike days), so this is a label, not a size cut.
    spike = bool(side > 0 and t in ('A', 'B') and 16 <= int(x.get('he', 0)) <= 21)
    cu, c5 = i.get('cushion'), i.get('cushion5')
    c2b = bool(CUSHION_C2B and t == 'C' and x['read'] < 0 and cu is not None and cu >= CUSHION_MIN and c5 is not None and c5 >= 15 and not i.get('xbrake') and i.get('x_dev') is not None and i.get('x_dny') is not None)   # fail-safe: no overwrite if the same-day check can't be made   # Dec 21 2026: + 5-day check + step-change brake
    if c2b: t, side, act = 'B', -1, f'Half-size short: card against a negative read, but exports are absorbing surprises ({cu:.0f} MW per 100 over 14 days, {c5:.0f} over 5)'
    # Dec 21 2026 (East; research/read_v6): conflict hours with a POSITIVE read become half-size longs when exports are firming (step-change
    # brake) or a cold snap is forecast. Sep 2025-Dec 2026 +$960/MW at half size, 108 h, 55% won, 9 months better / 4 worse, worst day -$110;
    # conflict hours with a positive read WITHOUT that trigger lost -$4,274.
    c2l = bool(CUSHION_C2B and t == 'C' and x['read'] > 0 and (i.get('xbrake') or i.get('xcold')))
    if c2l: t, side, act = 'B', 1, 'Half-size long: card against a positive read, but ' + ('exports are firming (step-change brake)' if i.get('xbrake') else 'a cold snap is forecast')
    # Label only: A longs while exports are absorbing surprises and the spike screen is off have been weak (98 h, -$154/MW, 34% won).
    scr = bool((i.get('eg') or 0) >= 70 and (i.get('w3') if i.get('w3') is not None else 1) <= 0 and (i.get('load_gap') if i.get('load_gap') is not None else -1) >= 0)
    act_on = bool(cu is not None and cu >= CUSHION_MIN and c5 is not None and c5 >= 15 and not i.get('xbrake') and i.get('x_dev') is not None and i.get('x_dny') is not None)
    lowodds = bool(t == 'A' and side > 0 and act_on and not scr)
    x.update(card=sc, card_pts=pts, thin=thin, tier=t, side=side, action=act, soft=soft, spike=spike, c2b=c2b, c2l=c2l, lowodds=lowodds, screen=scr)
    return x

def seed_log():
    import os
    if os.path.exists(LOG): return
    rows = []
    for z in ('EAST', 'OTTAWA'):
        f = f'data/research/physics_history_{z}.csv'
        if os.path.exists(f):
            t = pd.read_csv(f); t['zone'] = z; t['src'] = 'backtest'; rows.append(t[['date', 'zone', 'he', 'read', 'score', 'tier', 'side', 'soft', 'src']])
    if rows: pd.concat(rows).to_csv(LOG, index=False)

def track():
    """Daily log split by tier (A and B, 1 MW per hour) for the last 14 settled days, plus 14/30-day summaries and the soft-flag record."""
    import os, common as C
    if not os.path.exists(LOG): return {}
    l = pd.read_csv(LOG); p = C.prices()[['zone', 'date', 'he', 'da', 'rt']]
    if 'soft' not in l: l['soft'] = False
    l['soft'] = l.soft.fillna(False).astype(bool)
    m = l.merge(p, on=['zone', 'date', 'he'], how='inner').dropna(subset=['da', 'rt']); m['rd'] = m.rt - m.da; m['pnl'] = m.side * m.rd
    out = {}
    def tier_day(x):
        if x.empty: return None
        sd = 'long' if (x.side > 0).all() else 'short' if (x.side < 0).all() else 'mixed'
        return dict(h=int(len(x)), pnl=round(float(x.pnl.sum())), right=int((x.pnl > 0).sum()), hrs=[int(h) for h in x.he], side=sd, soft=int(x.soft.sum()))
    def summ(x, days):
        x = x[x.date.isin(days)]
        if x.empty: return dict(h=0)
        g = x.groupby('date').pnl.sum()
        return dict(h=int(len(x)), pnl=round(float(x.pnl.sum())), per=round(float(x.pnl.mean()), 2), hit=round(float((x.pnl > 0).mean()) * 100), days_up=int((g > 0).sum()), days=int(g.size))
    for z in ('EAST', 'OTTAWA'):
        k = m[m.zone == z]; k = k[k.groupby('date').he.transform('size') >= 20]
        if k.empty: continue
        dates = sorted(k.date.unique()); rows = []
        for d in dates[-14:]:
            g = k[k.date == d]; rows.append(dict(date=d, src=g.src.iloc[-1], A=tier_day(g[g.tier == 'A']), B=tier_day(g[g.tier == 'B'])))
        S = {}
        for t in ('A', 'B'):
            for n in (14, 30): S[f'{t}{n}'] = summ(k[k.tier == t], dates[-n:])
        sl = k[k.soft & k.tier.isin(['A', 'B'])]; S['soft30'] = summ(sl, dates[-30:]); S['soft_all'] = summ(sl, dates)
        if S['soft_all'].get('h'): S['soft_all']['up'] = round(float((sl.rd > 0).mean()) * 100)
        live = k[k.src == 'live']
        out[z] = dict(days=rows, summ=S, live=None if live.empty else dict(days=int(live.date.nunique()), pnl=round(float(live.pnl[live.tier.isin(['A', 'B'])].sum()))))
        # Nov 2 2026: the card on its own (display only) -- 1 MW per hour in the card's direction, strong |card| >= 3 and lean |card| 1-2, whatever the read says
        c = k.assign(side=np.sign(k.score), pnl=np.sign(k.score) * k.rd); c = c[c.side != 0]
        cs, cl = c[c.score.abs() >= 3], c[c.score.abs() < 3]
        crow = [dict(date=d, src=k[k.date == d].src.iloc[-1], S=tier_day(cs[cs.date == d]), L=tier_day(cl[cl.date == d])) for d in dates[-14:]]
        CS = {f'{t}{n}': summ(x, dates[-n:]) for t, x in (('S', cs), ('L', cl)) for n in (14, 30)}
        CS['Sall'] = summ(cs, dates); CS['Lall'] = summ(cl, dates); CS['from'] = dates[0]
        out[z]['card'] = dict(days=crow, summ=CS)
    return out

def topup_log(D):
    """Nov 1 2026: past days missing from the log (no live run that day, or added late to the history) come in from the walk-forward history as 'backtest'."""
    import os
    if not os.path.exists(LOG): return
    l = pd.read_csv(LOG); add = []
    for z in ('EAST', 'OTTAWA'):
        f = f'data/research/physics_history_{z}.csv'
        if not os.path.exists(f): continue
        h = pd.read_csv(f, low_memory=False); have = set(l[l.zone == z].date)
        h = h[(h.date < D) & ~h.date.isin(have)]
        if len(h): h = h.assign(zone=z, src='backtest'); add.append(h[['date', 'zone', 'he', 'read', 'score', 'tier', 'side', 'soft', 'src']])
    if add: pd.concat([l] + add).sort_values(['zone', 'date', 'he']).to_csv(LOG, index=False)

def build_bundle(D, bundle):
    import os
    seed_log(); topup_log(D); r = build(D, bundle); new = []
    for z, h in r['hubs'].items():
        for x in h['rows']:
            annotate(x)
            new.append(dict(date=D, zone=z, he=x['he'], read=x['read'], score=x['card'], tier=x['tier'], side=x['side'], soft=x['soft'], src='live'))
    if new:
        old = pd.read_csv(LOG) if os.path.exists(LOG) else pd.DataFrame()
        if len(old): old = old[old.date != D]
        pd.concat([old, pd.DataFrame(new)]).to_csv(LOG, index=False)
    try: r['test'] = json.load(open('data/research/physics_tiers_test.json')); r['bands'] = json.load(open('data/research/physics_bands.json'))
    except Exception: pass
    try: r['track'] = track()
    except Exception as ex: r['track'] = {}; print('physics track skipped:', ex)
    return r

if __name__ == '__main__':
    D = sys.argv[1]; r = build(D)
    (Path := __import__('pathlib').Path)('data/research').mkdir(exist_ok=True)
    json.dump(r, open(f'data/research/physics_read_{D}.json', 'w'))
    for z, h in r['hubs'].items():
        print(z, 'trained on', h['train_hours'], 'h; missing:', h['missing'] or 'none')
        for x in h['rows']: print(f" HE{x['he']:>2} read {x['read']:+5.1f}  " + '  '.join(f"{k} {v:+.1f}" for k, v in x['pieces'].items()) + f"  | RT-DA {x['rd']}")
