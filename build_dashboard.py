"""Builds dashboard.html from zippto.db and results.json (run run.py and analysis.py first)."""
import sqlite3,json,pathlib,pandas as pd
here=pathlib.Path(__file__).parent; c=sqlite3.connect(here/'zippto.db'); r=json.load(open(here/'results.json'))
f=pd.read_sql('select city,period,ts_ist,gmv,refund,post,net_rev-rider-packaging v,(delivered_minutes<=promised_minutes) ot from fact',c)
f['week']=pd.to_datetime(f.ts_ist).dt.to_period('W').dt.start_time.dt.strftime('%Y-%m-%d')
cube=f.groupby(['city','week','period']).agg(n=('v','size'),gmv=('gmv','sum'),ref=('refund','sum'),ot=('ot','sum'),v=('v','sum')).reset_index()
data=dict(cube=cube.round(1).to_dict('records'),cost={x.city:x.cost for x in pd.read_sql('select * from night_store_cost',c).itertuples()},
 stores=[dict(s=s['store_id'],city=s['city'],n=round(s['per_night'],1),cm=round(s['cm_order'],2)) for s in r['stores']],
 scen=r['city'],exp=r['exp'])
html=(here/'template.html').read_text().replace('__DATA__',json.dumps(data))
(here/'dashboard.html').write_text(html)
