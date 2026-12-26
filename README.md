# Zippto Night Owl (India AI Open, Round 2, Data Analyst)

**Dashboard (Streamlit):** https://zippto-night-owl-hafshan.streamlit.app/

**Report:** `zippto night owl project.pdf` (CFO memo on page 1)

**Finding:** night delivery lost about ₹6.3 lakh in 8 weeks (−₹21.52 per night order; day +₹97.17).
Free night delivery lifted night orders 14.85% on average, but the lift faded from +37% in week 1 to 0% in week 8,
and night contribution per assigned user (before store costs) fell 31%.

## Reproduce
Put the dataset's CSV files in a folder, then:

    pip install pandas numpy streamlit
    python run.py <data_dir>       # builds zippto.db, prints all 12 answers
    python analysis.py <data_dir>  # pandas cross-check and scenarios
    python extra.py <data_dir>     # data quality, unit economics, experiment, bonus, dashboard data
    streamlit run app.py           # dashboard

| File | Contents |
|---|---|
| 01_clean.sql | cleaning, deduplication, fact table, costs |
| 02_questions.sql | the 12 business questions |
| app.py, orders_app.csv.gz | the Streamlit dashboard and its data |
| index.html, template.html, build_dashboard.py | an earlier static summary page |

## Assumptions
- `legacy_pos` timestamps are UTC (+5:30 applied); `app` timestamps are IST.
- One row per `order_id`; test and cancelled orders excluded; refunds follow the original order.
- Margin follows `cost_sheet.json`; refunds are not deducted (with them: night −₹34.44, day ₹86.76).

Built with AI assistance (Claude).
