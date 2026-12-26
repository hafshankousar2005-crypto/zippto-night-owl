"""Independent pandas cross-check of the SQL, plus experiment and scenario analysis. Usage: python analysis.py <data_dir>"""
import sys,json,sqlite3,pathlib,numpy as np,pandas as pd
d=pathlib.Path(sys.argv[1]); here=pathlib.Path(__file__).parent
o=pd.read_csv(d/'orders.csv')
ndup=len(o)-o.order_id.nunique(); utc=o.created_at.str.endswith('Z').sum()
t=pd.to_datetime(o.created_at.str.replace('Z','').str.replace('T',' '))+pd.to_timedelta(np.where(o.created_at.str.endswith('Z'),330,0),'min')
o['ts']=t; o=o.drop_duplicates('order_id')
x=o[(o.status=='DELIVERED')&~o.is_test]; p=x[x.ts>='2026-09-28']; night=p.ts.dt.hour<4
chk={'q1':len(x),'q3':round(100*night.mean(),2),'aov_night':round(p[night].gmv.mean(),2),'aov_day':round(p[~night].gmv.mean(),2),'dups':int(ndup),'utc':int(utc)}
print('pandas check',chk)
assert chk=={'q1':316981,'q3':16.89,'aov_night':475.08,'aov_day':575.3,'dups':3702,'utc':102224}

c=sqlite3.connect(here/'zippto.db')
f=pd.read_sql('select * from fact',c); a=pd.read_sql('select * from assignment',c)
cost=pd.read_sql('select * from night_store_cost',c).set_index('city')
f['var']=f.net_rev-f.rider-f.packaging
def per_user(q,val):
    s=q.groupby('customer_id')[val].sum() if val else q.groupby('customer_id').size()
    return a.assign(v=a.customer_id.map(s).fillna(0))
post=f[f.post==1]; n=post[post.period=='night']; dy=post[post.period=='day']; pre=f[f.post==0]
exp={}
for name,q,val in [('night_orders',n,None),('any_night',n,'any'),('day_orders',dy,None),('pre_orders',pre,None),('night_cm',n,'var'),('total_cm',post,'var')]:
    u=per_user(q,None if val in (None,'any') else val)
    if val=='any': u['v']=(u.v>0).astype(float)
    g=u.groupby('experiment_group').v.agg(['mean','var','count'])
    tr,co=g.loc['free_delivery'],g.loc['control']
    diff=tr['mean']-co['mean']; se=np.sqrt(tr['var']/tr['count']+co['var']/co['count'])
    exp[name]=dict(control=co['mean'],free=tr['mean'],diff=diff,lo=diff-1.96*se,hi=diff+1.96*se,lift=100*diff/co['mean'])
print(pd.DataFrame(exp).T.round(4))
# scenarios, 8 weeks since launch; 'fee25' applies control-group behaviour to all assigned users
ctrl=set(a[a.experiment_group=='control'].customer_id); scale=len(a)/len(ctrl)
act=n.groupby('city')['var'].sum()-cost.cost
fee=n[n.customer_id.isin(ctrl)].groupby('city')['var'].sum()*scale-cost.cost
tab=pd.DataFrame({'actual':act,'fee25':fee}).round(0); print(tab,tab.sum())
s=n.groupby('store_id').agg(orders=('var','size'),var=('var','sum'),city=('city','first'))
s['per_night']=s.orders/56; s['cm_order']=(s['var']-56*2300)/s.orders
s['breakeven_per_night']=2300/(s['var']/s.orders); print(s.round(2))
var_ctrl=n[n.customer_id.isin(ctrl)]['var'].mean(); var_free=n[~n.customer_id.isin(ctrl)]['var'].mean()
print('var cm ctrl/free',var_ctrl,var_free,'breakeven',2300/var_ctrl,2300/var_free)
# sensitivity: refunds deducted from margin
for per,q in [('day',dy),('night',n)]:
    tot=q['var'].sum()-q.refund.sum()-(cost.cost.sum() if per=='night' else 0); print('refund-inclusive',per,tot/len(q))
w=f.assign(wk=pd.to_datetime(f.ts_ist).dt.to_period('W').dt.start_time.dt.strftime('%d %b'),k=pd.to_datetime(f.ts_ist).dt.to_period('W'))
w=w.groupby(['k','period']).size().unstack(fill_value=0); print(w)
print('ontime pre',(pre.delivered_minutes<=pre.promised_minutes).mean())
json.dump(dict(exp=exp,city=tab.to_dict('index'),stores=s.reset_index().to_dict('records'),
  weekly=[dict(week=str(k.start_time.date()),day=int(r.get('day',0)),night=int(r.get('night',0))) for k,r in w.iterrows()],
  hourly=post.assign(ot=(post.delivered_minutes<=post.promised_minutes)).groupby('hr').agg(orders=('var','size'),cm=('var','mean'),ontime=('ot','mean')).reset_index().to_dict('records')),
  open(here/'results.json','w'),default=float,indent=1)
