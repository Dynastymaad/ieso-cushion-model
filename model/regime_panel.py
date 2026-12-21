"""Dec 21 2026: Regime panel (DISPLAY ONLY -- nothing here changes the read, card, tiers or ladders).
Why: last winter's anchors stopped working from late Nov 2026. The two things that drifted were (1) the vendors' load bias (Meteologica ran
~115 MW above actual load, so the card's load points leaned long and blocked shorts the read wanted) and (2) how much RT responds to a
surprise (load over + wind under): $4.6/100 MW last winter -> $1.4 now (research/read_v6, Dec 20 2026). This panel tracks those and a few
other health numbers on the trailing 21 settled days (through D-2) against the trailing 90, and raises a red banner when one drifts.
(Dec 21 2026: the regime-gated 'conflict -> B short' paper rule was removed at the desk's request -- not traded or tracked.)
Writes bundle['regime']."""
import sys, json; sys.path.insert(0, 'model')
import numpy as np, pandas as pd, common as C
BP = C.ROOT / 'site' / 'data' / 'bundle.json'
SENS_LO, BIAS_HI, CORR_LO = 2.0, 100.0, 0.05

def hist(z='EAST'):
    h = pd.read_csv(C.DATA / 'research' / f'physics_history_{z}.csv', low_memory=False)
    h['eg'] = h.gas_hat / h.gas_av * 100; h['surp'] = (h.ont_dem - h.dem_fc) - (h.g_wind - h.wind_fc)
    c2l = h.c2l.fillna(False).astype(bool) if 'c2l' in h else False
    w = np.select([h.tier == 'A', (h.tier == 'B') & (h.side < 0), (h.tier == 'B') & (h.side > 0) & c2l], [1.0, 0.5, 0.5], 0.0); h['w'] = w; h['pnl'] = w * h.side * h.rd
    return h

def sens(g):
    g = g[(g.eg >= 55) & g.surp.notna() & g.rd.notna()]
    return float(np.polyfit(g.surp.clip(-1500, 1500), g.rd.clip(-80, 300), 1)[0] * 100) if len(g) >= 60 else None

def window(h, D, days):
    end = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); start = (pd.Timestamp(D) - pd.Timedelta(days=2 + days)).strftime('%Y-%m-%d')
    return h[(h.date > start) & (h.date <= end) & h.rd.notna()]

def metrics(g):
    r = lambda v, k=1: None if v is None or pd.isna(v) else round(float(v), k)
    neg = g[g.read < 0]; ab = g[g.w > 0]
    return dict(hours=int(len(g)), sens=r(sens(g), 2),
                spike70=r((g[g.eg >= 70].rd >= 50).mean() * 100 if (g.eg >= 70).any() else None), n70=int((g.eg >= 70).sum()),
                bias_met=r((g.lf_meteologica - g.ont_dem).mean(), 0), bias_tes=r((g.lf_tesla - g.ont_dem).mean(), 0), bias_ieso=r((g.dem_fc - g.ont_dem).mean(), 0),
                blocked=r((neg.tier == 'C').mean() * 100 if len(neg) else None), short_win=r((neg.rd < 0).mean() * 100 if len(neg) else None),
                corr=r(g.read.corr(g.rd, method='spearman'), 2), usd_mwh=r(ab.pnl.sum() / ab.w.sum() if ab.w.sum() else None),
                a_short=int(((g.tier == 'A') & (g.side < 0)).sum()), a_long=int(((g.tier == 'A') & (g.side > 0)).sum()))

def build(b):
    D = b['target']; h = hist('EAST')
    now, base = metrics(window(h, D, 21)), metrics(window(h, D, 90))
    p14 = metrics(window(h, D, 14))['usd_mwh']
    al = []
    if now['sens'] is not None and (now['sens'] < SENS_LO or (base['sens'] and now['sens'] < 0.5 * base['sens'])):
        al.append(f"Surprises are barely moving RT: ${now['sens']:.1f} per 100 MW over the last 21 days (90-day ${base['sens']:.1f}; last winter about $4.6). A longs are spike bets only.")
    if now['bias_met'] is not None and abs(now['bias_met']) > BIAS_HI:
        al.append(f"Meteologica load is running {'high' if now['bias_met'] > 0 else 'low'} by {abs(now['bias_met']):.0f} MW on average (last 21 days): the card's load points lean {'long' if now['bias_met'] > 0 else 'short'} for that reason alone.")
    if now['corr'] is not None and now['corr'] < CORR_LO:
        al.append(f"The read has lost its edge lately: rank correlation with RT-DA {now['corr']:+.2f} over 21 days (90-day {base['corr']:+.2f}).")
    if p14 is not None and p14 < 0:
        al.append(f"Model trades (A + B shorts, desk sizes) are losing over the last 14 settled days: {p14:+.1f} $/MWh.")
    if now['blocked'] is not None and now['blocked'] > 10 and (now['short_win'] or 0) >= 65:
        al.append(f"Shorts are being blocked: {now['blocked']:.0f}% of hours with a negative read were conflict (card against), while shorts won {now['short_win']:.0f}% of those hours.")
    # Dec 21 2026: export cushion (export_cushion.py): 14-day + 5-day measure, same-day step-change brake, cold-snap warning
    cu = c5 = dny = xdv = None; brake = cold = False; dt_ = None
    try:
        i0 = next(r['inputs'] for r in b['physics']['hubs']['EAST']['rows'] if r.get('inputs', {}).get('cushion') is not None)
        cu, c5, brake, cold, dny, xdv = i0.get('cushion'), i0.get('cushion5'), bool(i0.get('xbrake')), bool(i0.get('xcold')), i0.get('x_dny'), i0.get('x_dev')
    except Exception: pass
    hc = h.dropna(subset=['cushion']).drop_duplicates('date').set_index('date').cushion if 'cushion' in h else pd.Series(dtype=float)
    end = (pd.Timestamp(D) - pd.Timedelta(days=1)).strftime('%Y-%m-%d'); prev7 = hc[(hc.index <= end)].tail(7)
    cu90 = round(float(hc.tail(90).mean()), 0) if len(hc) else None
    on = cu is not None and cu >= 25 and c5 is not None and c5 >= 15 and not brake
    why = 'ON' if on else ('OFF: step-change brake' if brake and cu is not None and cu >= 25 else 'OFF: 5-day cushion under 15' if cu is not None and cu >= 25 else 'OFF: 14-day cushion under 25')
    try:
        i0x = b['physics']['hubs']['EAST']['rows'][0]['inputs']
        miss = [n for n, k in (('NY Zone A day-ahead (run model/ny_topup.py)', 'x_dny'), ("today's exports HE1-8 (re-run after 08:32 ET)", 'x_dev'), ('14-day export cushion', 'cushion'), ('5-day export cushion', 'cushion5')) if i0x.get(k) is None]
        if miss: al.append('Card overrides are OFF until these are in: ' + ', '.join(miss) + '. The read and all other calls are unaffected.')
    except Exception: pass
    if brake: al.append(f"Possible step change: NY is pricing ${dny:+.0f} more over our DA forecast than last week and exports ran {xdv:+.0f} MW above IESO's plan this morning (HE1-8). Exports may be firming up: the card is NOT overruled today (conflict hours stay conflict).")
    if cu is not None and cu >= 25 and c5 is not None and c5 < 15: al.append(f"Exports have absorbed less over the last 5 days (5-day cushion {c5:.0f} MW per 100, 14-day {cu:.0f}): conflict hours stay conflict until both agree.")
    if cu is not None and cu < 25 and (prev7 >= 25).any(): al.append(f"Exports have stopped absorbing surprises: 14-day cushion {cu:.0f} MW per 100 MW (was 25+ in the last week). Conflict shorts are off; spikes are more likely in tight hours.")
    if cold: al.append("Cold snap: tomorrow's forecast temperature is 5 C+ below last week's. Tight hours on such days have spiked about twice as often (2.6 vs 1.1 spike hours a day): be careful with any short in tight hours.")
    out = dict(date=D, now=now, base=base, p14=p14, alerts=al, cushion=None if cu is None else round(float(cu), 0), cushion5=None if c5 is None else round(float(c5), 0), cushion90=cu90, c2b_state=why, brake=brake, cold=cold)
    b['regime'] = out; return out

if __name__ == '__main__':
    b = json.loads(BP.read_text()); o = build(b)
    BP.write_text(json.dumps(b, default=float).replace('NaN', 'null'))
    print('regime ->', o['date'], '| alerts', len(o['alerts']))
    for a in o['alerts']: print('  !', a)
