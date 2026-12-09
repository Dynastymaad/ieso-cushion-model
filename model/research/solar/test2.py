import pandas as pd, numpy as np
v=pd.read_csv('model/research/solar/valley_frame.csv'); v['d']=pd.to_datetime(v.date); v['m']=v.d.dt.month
v['win']=v.m.isin([10,11,12,1,2,3])
# IESO's implied sky (its total solar forecast vs the clear-sky level for that month/hour = 95th pct of the trailing 45 days) vs HRRR's cloud cover
v['ieso_tot']=v.solar_fc+v.emb_fc
f=lambda g: pd.Series({'hrs':len(g),'days':g.date.nunique(),'IESO solar fc':g.ieso_tot.mean(),'grid miss':g.grid_miss.mean(),'load miss':g.load_miss.mean(),'RT-DA avg':g.rd.mean(),'RT-DA med':g.rd.median(),'RT>DA%':(g.rd>0).mean()*100})
v['CC']=pd.cut(v.cc_d1,[-1,40,70,90,101],labels=['HRRR cloud <40%','40-70%','70-90%','90%+'])
for w,lab in ((True,'OCT-MAR'),(False,'APR-SEP')):
    print('\n==',lab,'valley HE9-15, by HRRR day-ahead cloud cover'); print(v[v.win==w].groupby('CC',observed=True).apply(f,include_groups=False).round(1).to_string())
# Disagreement with IESO, embedded part only, and does it show up in load? OLS with hour+month dummies, day-clustered SE
def ols(df,y,xs):
    D=pd.get_dummies(df[['he','m']].astype(str),drop_first=True).astype(float)
    X=np.c_[np.ones(len(df)),df[xs].values,D.values]; Y=df[y].values
    b=np.linalg.lstsq(X,Y,rcond=None)[0]; e=Y-X@b; XtXi=np.linalg.pinv(X.T@X)
    S=sum(np.outer(X[i].T@e[i],X[i].T@e[i]) for i in [np.where(df.date.values==dd)[0] for dd in df.date.unique()])
    se=np.sqrt(np.diag(XtXi@S@XtXi)); return b[1:1+len(xs)],se[1:1+len(xs)]
v['emb_gap']=v.frac.clip(-1,2)*v.emb_fc; v['grid_gap']=v.hrrr_grid-v.solar_fc
for w,lab in ((True,'OCT-MAR'),(False,'APR-SEP')):
    g=v[(v.win==w)].dropna(subset=['load_miss','emb_gap','grid_gap','rd'])
    b,se=ols(g,'load_miss',['emb_gap']); print(f'\n{lab}: load miss per MW of HRRR-sunnier-than-IESO embedded solar: {b[0]:+.2f} (se {se[0]:.2f}); -1 would mean it all shows up in load')
    b,se=ols(g,'grid_miss',['grid_gap']); print(f'{lab}: grid solar miss per MW of HRRR-sunnier-than-IESO grid solar: {b[0]:+.2f} (se {se[0]:.2f})')
    g2=g.assign(rdc=g.rd.clip(-150,300)); b,se=ols(g2,'rdc',['emb_gap']); print(f'{lab}: RT-DA $ per 100 MW HRRR-sunnier embedded solar: {100*b[0]:+.2f} (se {100*se[0]:.2f})')
