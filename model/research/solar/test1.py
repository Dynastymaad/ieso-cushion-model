import pandas as pd, numpy as np
x=pd.read_csv('model/research/solar/solar_frame.csv').sort_values(['date','he']).reset_index(drop=True)
for c in ('sw_now','sw_d1','cc_d1'): x[c]=x[c].shift(-1)          # Open-Meteo radiation is the mean of the PRECEDING hour: fix the 1-h label
v=x[x.he.between(9,15)].copy(); v['d']=pd.to_datetime(v.date)
day=v.groupby('d').agg(sf=('solar_fc','sum'),sw=('sw_d1','sum')); day=day.asfreq('D')
k=(day.sf.shift(2).rolling(30,min_periods=10).sum()/day.sw.shift(2).rolling(30,min_periods=10).sum())   # IESO-per-W/m2, trailing, through D-2
v['k']=v.d.map(k); v['hrrr_grid']=v.k*v.sw_d1
v['frac']=(v.hrrr_grid+1)/(v.solar_fc+1)-1
v['gap_tot']=(v.hrrr_grid-v.solar_fc)+(v.frac.clip(-1,2))*v.emb_fc        # + = HRRR sunnier than IESO, MW (grid + embedded)
v['grid_miss']=v.g_solar-v.solar_fc; v['load_miss']=v.ont_dem-v.dem_fc
v=v.dropna(subset=['gap_tot','grid_miss'])
v['win']=v.d.dt.month.isin([10,11,12,1,2,3])
print('valley hours',len(v),v.date.min(),v.date.max())
print('accuracy vs actual grid solar (MAE MW): IESO',round(v.grid_miss.abs().mean(),1),'| HRRR-implied',round((v.g_solar-v.hrrr_grid).abs().mean(),1),'| average of both',round((v.g_solar-(v.hrrr_grid+v.solar_fc)/2).abs().mean(),1))
for w,g in v.groupby('win'):
    print(('Oct-Mar' if w else 'Apr-Sep'),'MAE IESO',round(g.grid_miss.abs().mean(),1),'HRRR',round((g.g_solar-g.hrrr_grid).abs().mean(),1),'avg',round((g.g_solar-(g.hrrr_grid+g.solar_fc)/2).abs().mean(),1),'| IESO grid fc avg',round(g.solar_fc.mean()),'emb avg',round(g.emb_fc.mean()))
v['B']=pd.cut(v.gap_tot,[-1e9,-300,-100,100,300,1e9],labels=['HRRR much cloudier (<-300)','cloudier (-300..-100)','agree (+-100)','sunnier (100..300)','much sunnier (>300)'])
f=lambda g: pd.Series({'hrs':len(g),'gap MW':g.gap_tot.mean(),'grid miss':g.grid_miss.mean(),'load miss':g.load_miss.mean(),'RT-DA avg':g.rd.mean(),'RT-DA med':g.rd.median(),'RT>DA%':(g.rd>0).mean()*100})
print('\nALL MONTHS:'); print(v.groupby('B',observed=True).apply(f).round(1).to_string())
print('\nOCT-MAR:'); print(v[v.win].groupby('B',observed=True).apply(f).round(1).to_string())
print('\ncorr(gap_tot, grid_miss)',round(v.gap_tot.corr(v.grid_miss),3),' corr(gap_tot, load_miss)',round(v.gap_tot.corr(v.load_miss),3),' corr(gap_tot, rd)',round(v.gap_tot.corr(v.rd.clip(-150,300)),3))
v.to_csv('model/research/solar/valley_frame.csv',index=False)
r=v[v.date>='2026-12-01'].groupby('date').agg(ieso_grid=('solar_fc','mean'),hrrr_grid=('hrrr_grid','mean'),actual=('g_solar','mean'),emb=('emb_fc','mean'),gap=('gap_tot','mean'),load_miss=('load_miss','mean'),rd=('rd','mean')).round(0); print(r.to_string())
