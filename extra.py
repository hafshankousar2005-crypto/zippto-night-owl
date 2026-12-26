"""Data quality, unit economics, experiment readout and bonus analysis. Usage: python extra.py <data_dir>  (run run.py first).
Also writes orders_app.csv.gz, the file behind the Streamlit dashboard."""
import sys,sqlite3,pathlib,json,math,numpy as np,pandas as pd
d=pathlib.Path(sys.argv[1]); here=pathlib.Path(__file__).parent; c=sqlite3.connect(here/'zippto.db')
raw=pd.read_csv(d/'orders.csv'); ded=pd.read_sql('select order_id,status,is_test,city from dedup',c)
out={}
canon=['Bengaluru','Mumbai','Gurugram','Hyderabad']
test=ded.is_test==1
out['quality']=[('Raw rows',len(raw),'Starting point'),
 ('Duplicate order rows',len(raw)-len(ded),f'Kept one per order_id: {len(raw):,} -> {len(ded):,}'),
 ('Test orders',int(test.sum()),f'Removed: {len(ded):,} -> {(~test).sum():,}'),
 ('Refund rows (negative)',int((~test&(ded.status=="REFUNDED")).sum()),'Moved to a refunds table, linked by order_id'),
 ('Cancelled orders',int((~test&(ded.status=="CANCELLED")).sum()),'Excluded'),
 ('Delivered orders after cleaning',int((~test&(ded.status=="DELIVERED")).sum()),'Final analysis rows'),
 ('City spelling variants (raw rows)',int((~raw.city.isin(canon)).sum()),f'{raw.city.nunique()} spellings -> 4 cities'),
 ('UTC timestamps (raw rows)',int(raw.created_at.str.endswith("Z").sum()),'Added 5:30 to get IST')]
# effect of getting timezones wrong
u=pd.read_sql("select o.created_at,d.ts_ist from orders d join (select order_id,min(created_at) created_at from orders_raw where created_at like '%Z' group by 1) o using(order_id) where d.post",c)
out['tz_flips']=int(((pd.to_datetime(u.created_at.str[:19]).dt.hour<4)!=(pd.to_datetime(u.ts_ist).dt.hour<4)).sum())
f=pd.read_sql('select order_id,customer_id,store_id,city,ts_ist,hr,period,post,gmv,discount,delivery_fee,net_rev,rider,packaging,refund,delivered_minutes<=promised_minutes ontime from fact',c)
a=pd.read_sql('select customer_id,experiment_group g from assignment',c)
cost=pd.read_sql('select city,cost from night_store_cost',c).set_index('city').cost
nm=(f.post==1)&(f.period=='night')
alloc=cost/f[nm].groupby('city').size()
f['store_cost']=np.where(nm,f.city.map(alloc),0.0); f['margin']=f.net_rev-f.rider-f.packaging-f.store_cost
f['band']=pd.cut(f.hr,[-1,3,11,16,21,23],labels=['00-04 Night','06-12 Morning','12-17 Afternoon','17-22 Evening','22-24 Late']).astype(str)
p=f[f.post==1]
def buildup(g):
    x=p.groupby(g)[['gmv','discount','net_rev','rider','packaging','store_cost','margin']].mean(); x['orders']=p.groupby(g).size(); return x.round(2)
out['band']=buildup('band').reset_index().to_dict('records')
out['city_period']=buildup(['city','period']).reset_index().to_dict('records')
out['city_band']=p.pivot_table(index='city',columns='band',values='margin').round(2).reset_index().to_dict('records')
# experiment
def test2(t,co):
    t,co=np.asarray(t,float),np.asarray(co,float); diff=t.mean()-co.mean(); se=math.sqrt(t.var(ddof=1)/len(t)+co.var(ddof=1)/len(co))
    return dict(control=co.mean(),free=t.mean(),diff=diff,lo=diff-1.96*se,hi=diff+1.96*se,p=math.erfc(abs(diff/se)/math.sqrt(2)))
n=p[p.period=='night']
us=a.set_index('customer_id')
ag=n.groupby('customer_id').agg(orders=('gmv','size'),aov=('gmv','mean'),var=('margin','size'))
us['orders']=ag.orders; us['aov']=ag.aov
us['cm']=(n.net_rev-n.rider-n.packaging).groupby(n.customer_id).sum()
us[['orders','cm']]=us[['orders','cm']].fillna(0); us['conv']=(us.orders>0).astype(float)
us['pre']=f[f.post==0].groupby('customer_id').size(); us['pre_gmv']=f[f.post==0].groupby('customer_id').gmv.sum(); us[['pre','pre_gmv']]=us[['pre','pre_gmv']].fillna(0)
T,C=us[us.g=='free_delivery'],us[us.g=='control']
out['exp']={k:test2(T[v].dropna(),C[v].dropna()) for k,v in [('Conversion (any night order)','conv'),('Night orders per assigned user','orders'),('Frequency (orders per night buyer)',None),('AOV per night buyer (Rs)','aov'),('Night contribution per user before store cost (Rs)','cm')] if v}
out['exp']['Frequency (orders per night buyer)']=test2(T[T.orders>0].orders,C[C.orders>0].orders)
out['balance']={'Orders per user before launch':test2(T.pre,C.pre),'GMV per user before launch (Rs)':test2(T.pre_gmv,C.pre_gmv)}
N=len(us); chi=(len(T)-N/2)**2/(N/2)+(len(C)-N/2)**2/(N/2); out['srm']=dict(free=len(T),control=len(C),p=math.erfc(math.sqrt(chi/2)))
cu=pd.read_sql('select customer_id,city from customers',c).merge(a)
out['city_split']=(pd.crosstab(cu.city,cu.g,normalize='columns')*100).round(2).reset_index().to_dict('records')
n2=n.assign(week=((pd.to_datetime(n.ts_ist)-pd.Timestamp('2026-09-28')).dt.days//7+1))
weekly=[]
for w,q in n2.groupby('week'):
    k=q.groupby('customer_id').size(); r=test2(us[us.g=='free_delivery'].index.map(k).fillna(0),us[us.g=='control'].index.map(k).fillna(0))
    weekly.append(dict(week=int(w),control=r['control'],free=r['free'],lift=100*r['diff']/r['control'],lo=100*r['lo']/r['control'],hi=100*r['hi']/r['control']))
out['novelty']=weekly
# bonus 1: day ordering of night users vs others, change from before launch (difference in differences, not causal)
us['night_user']=us.conv>0
us['day_post']=p[p.period=='day'].groupby('customer_id').size(); us['day_post']=us.day_post.fillna(0)
us['change']=us.day_post-us.pre   # both windows are 8 weeks
r=test2(us[us.night_user].change,us[~us.night_user].change)
out['dayhabit']=dict(night_pre=us[us.night_user].pre.mean(),night_post=us[us.night_user].day_post.mean(),other_pre=us[~us.night_user].pre.mean(),other_post=us[~us.night_user].day_post.mean(),diff=r['diff'],lo=r['lo'],hi=r['hi'])
# bonus 2: 4-week night demand forecast = linear trend on weekly night orders, weeks 2-8 (week 1 is launch)
wk=n2.groupby('week').size(); X=wk.index[1:].values; Y=wk.values[1:]; b,a0=np.polyfit(X,Y,1); resid=Y-(a0+b*X)
sd=resid.std(ddof=2)
out['forecast']=[dict(week=int(w),orders=int(round(a0+b*w)),lo=int(round(a0+b*w-1.96*sd)),hi=int(round(a0+b*w+1.96*sd))) for w in range(9,13)]
json.dump(out,open(here/'extra.json','w'),indent=1,default=float)
app=f.merge(a,how='left',on='customer_id')
app=app.assign(date=app.ts_ist.str[:10],cust=app.customer_id.str[1:].astype(int),group=app.g.fillna('unassigned'))
app[['date','hr','band','city','store_id','group','cust','gmv','margin','ontime']].round(2).to_csv(here/'orders_app.csv.gz',index=False)
for k,v in out.items(): print(k,':',v,'\n')
