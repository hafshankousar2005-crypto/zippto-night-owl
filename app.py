"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
import pandas as pd, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    d = pd.read_csv("orders_app.csv.gz", parse_dates=["date"])
    d["week"] = (d.date - pd.to_timedelta(d.date.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    return d

d = load()
st.title("Zippto Night Owl")
st.caption("Cleaned delivered orders. Night = 00:00-04:00 IST. Night delivery launched 28 Sep 2026. "
           "Margin = 22% x (GMV - discount) + delivery fee - rider - packaging - night store cost "
           "(each city's store cost spread evenly over its night orders).")
s = st.sidebar
s.header("Filters")
since = s.checkbox("Since launch only", value=True)
city = s.multiselect("City", sorted(d.city.unique()))
band = s.multiselect("Hour band", sorted(d.band.unique()))
week = s.multiselect("Week (starting Monday)", sorted(d.week.unique()))
group = s.multiselect("Experiment group", sorted(d.group.unique()))

f = d[d.date >= "2026-09-28"] if since else d
for col, sel in [("city", city), ("band", band), ("week", week), ("group", group)]:
    if sel:
        f = f[f[col].isin(sel)]
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

def repeat_rate(x):
    return 100 * (x.groupby("cust").size() >= 2).mean()

c = st.columns(6)
c[0].metric("Orders", f"{len(f):,}")
c[1].metric("GMV", f"₹{f.gmv.sum()/1e7:,.2f} Cr")
c[2].metric("Average order", f"₹{f.gmv.mean():,.2f}")
c[3].metric("Margin per order", f"₹{f.margin.mean():,.2f}")
c[4].metric("Repeat rate", f"{repeat_rate(f):.1f}%")
c[5].metric("On time", f"{100*f.ontime.mean():.1f}%")

def table(x, by):
    g = x.groupby(by)
    t = g.agg(orders=("gmv", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
              margin_per_order=("margin", "mean"), on_time_pct=("ontime", "mean"))
    t["on_time_pct"] *= 100
    n = x.groupby([by, "cust"]).size()
    t["repeat_pct"] = (n >= 2).groupby(level=0).mean() * 100
    return t.round(2)

st.subheader("Weekly trend")
w = table(f, "week")
a, b = st.columns(2)
a.write("Orders"); a.line_chart(w.orders)
b.write("Margin per order (₹)"); b.line_chart(w.margin_per_order)

st.subheader("By hour band")
h = table(f, "band")
st.bar_chart(h.margin_per_order)
st.dataframe(h, use_container_width=True)

st.subheader("Drill down: city, then store")
st.dataframe(table(f, "city"), use_container_width=True)
pick = st.selectbox("Choose a city to see its stores", sorted(f.city.unique()))
st.dataframe(table(f[f.city == pick], "store_id"), use_container_width=True)

st.subheader("By experiment group")
st.dataframe(table(f, "group"), use_container_width=True)
