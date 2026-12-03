"""TEST ONLY. The exact morning physics read (inputs, card points, pieces, tier) for every delivery day, taken from the page
committed to git each morning (site/index.html embeds the bundle). Last commit per delivery date wins. -> read_v6/morning_reads.csv"""
import subprocess, json, re, pandas as pd
G = lambda *a: subprocess.run(['git', *a], capture_output=True, text=True, errors='ignore').stdout
commits = [l.split(' ', 1) for l in G('log', '--since=2026-10-29', '--format=%H %ad', '--date=iso', '--', 'site/index.html').strip().splitlines()]
rows, seen = [], {}
for h, ts in reversed(commits):                      # oldest first; later commits for the same date overwrite
    s = G('show', f'{h}:site/index.html'); i = s.find('"physics": {"date"')
    if i < 0: continue
    try: obj, _ = json.JSONDecoder().raw_decode(s[s.find('{', i):])
    except Exception: continue
    D = obj.get('date'); seen[D] = (h, ts)
    for z, hub in obj.get('hubs', {}).items():
        for r in hub.get('rows', []):
            rows.append(dict(date=D, zone=z, commit=h[:7], committed=ts, he=r['he'], read=r['read'], base=r.get('base'), card=r.get('card'), tier=r.get('tier'), side=r.get('side'), da_fc=r.get('da_fc'),
                             **{'i_' + k: v for k, v in r.get('inputs', {}).items()}, **{'c_' + k: v for k, v in (r.get('card_pts') or {}).items()}, **{'p_' + k: v for k, v in (r.get('pieces') or {}).items()}))
df = pd.DataFrame(rows)
df = df[df.commit == df.groupby('date').commit.transform('last')]
df.to_csv('model/research/read_v6/morning_reads.csv', index=False)
print(df.groupby('date').agg(commit=('commit', 'first'), at=('committed', 'first'), hours=('he', 'size')).to_string())
