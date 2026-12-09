"""Dec 8 2026 research: HRRR (NOAA, via Open-Meteo previous-runs API) day-ahead irradiance at Ontario solar centres.
previous_day1 = the value from the run ~1 day before (close to what is known at the 08:00 MT bid for HE9-15 tomorrow)."""
import json, urllib.request, pandas as pd, time, sys, os
PTS = {'Sarnia': (42.97, -82.40), 'Windsor': (42.30, -83.02), 'Chatham': (42.40, -82.19), 'London': (42.98, -81.25), 'Kitchener': (43.45, -80.49),
       'Toronto': (43.65, -79.38), 'Peterborough': (44.30, -78.32), 'Kingston': (44.23, -76.48), 'Ottawa': (45.42, -75.70), 'Hamilton': (43.26, -79.87)}
rows = []
for nm, (la, lo) in [(k, v) for k, v in PTS.items() if len(sys.argv) < 2 or k in sys.argv[1:]]:
    rows = []
    if os.path.exists(f'model/research/solar/hrrr_{nm}.csv'): print(nm, 'exists'); continue
    for a in pd.date_range('2025-06-01', '2026-12-01', freq='MS'):
        b = min(a + pd.offsets.MonthEnd(0), pd.Timestamp('2026-12-09')); a, b = a.strftime('%Y-%m-%d'), b.strftime('%Y-%m-%d')
        u = (f'https://previous-runs-api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&models=gfs_hrrr&start_date={a}&end_date={b}'
             '&hourly=shortwave_radiation,shortwave_radiation_previous_day1,cloud_cover_previous_day1&timezone=GMT')
        for k in range(5):
            try: d = json.loads(urllib.request.urlopen(u, timeout=90).read())['hourly']; break
            except Exception as ex: print(nm, a, 'retry', k, str(ex)[:60], flush=True); time.sleep(3 + 3 * k)
        else: continue
        rows.append(pd.DataFrame(d).assign(pt=nm)); time.sleep(0.5)
    pd.concat(rows).to_csv(f'model/research/solar/hrrr_{nm}.csv', index=False); print(nm, 'ok', sum(len(r) for r in rows), flush=True)
