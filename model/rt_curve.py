"""rt_curve.py -- shape x level RT range (Dec 6 2026). PAPER TRACK ONLY: logged next to the current range in data/rt_dist_log.csv, not shown, not traded.
Shape: binned quantiles of ln(RT / DA forecast) by expected gas use (gas need / gas available at the bid, 10 bins), fit on the last 120 days through D-2 (East).
Level: the model's DA forecast for the hour. Blend = average of this and the gradient-boosted range.
Tested Mar 1 - Dec 2 2026 (East): blend pinball 7.56 vs 7.72 (better in 10/10 months); range-screen longs +C$514k vs +C$469k but only 5/10 months better (all Jul-Nov)."""
import numpy as np, pandas as pd
Q = [10, 25, 50, 75, 90]

def hist(path):
    x = pd.read_csv(path, usecols=['date', 'he', 'da_fc', 'gas_hat', 'gas_av', 'rt'], low_memory=False)
    x['eg'] = x.gas_hat / x.gas_av * 100; x['rtc'] = x.rt.clip(lower=1); return x

def fit(x, D, win=120, nb=10):
    Dt = pd.Timestamp(D); cut = (Dt - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); lo = (Dt - pd.Timedelta(days=win + 2)).strftime('%Y-%m-%d')
    t = x[(x.date > lo) & (x.date <= cut)].dropna(subset=['eg', 'da_fc', 'rtc']); t = t[t.da_fc > 1]
    if len(t) < 500: return None
    edges = np.unique(np.quantile(t.eg, np.linspace(0, 1, nb + 1))); edges[0] = -1e9; edges[-1] = 1e9
    t = t.assign(b=np.digitize(t.eg, edges[1:-1]), lr=np.log(t.rtc / t.da_fc))
    tab = t.groupby('b').lr.quantile([q / 100 for q in Q]).unstack(); tab.columns = Q
    return edges, tab

def predict(model, eg, da_fc):
    """RT - DA quantiles {q: value} for one hour, or None."""
    if model is None or eg is None or da_fc is None or not np.isfinite(eg) or not np.isfinite(da_fc): return None
    edges, tab = model; b = int(np.digitize([eg], edges[1:-1])[0])
    if b not in tab.index: return None
    lr = np.maximum.accumulate(tab.loc[b].values.astype(float))
    return {q: float(da_fc * np.exp(v) - da_fc) for q, v in zip(Q, lr)}
