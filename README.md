# Zippto Night Owl (India AI Open, Round 2, Data Analyst)

**Finding:** night delivery lost about ₹6.3 lakh in 8 weeks (−₹21.52 per night order; day +₹97.17).
Free night delivery lifted night orders 14.85% but cut night contribution per assigned user by 31%.

## Reproduce
Put the dataset's CSV files in a folder, then:

    pip install pandas numpy
    python run.py <data_dir>              # builds zippto.db, prints all 12 answers
    python analysis.py <data_dir>         # pandas cross-check, experiment intervals, scenarios
    python build_dashboard.py             # writes dashboard.html

| File | Contents |
|---|---|
| 01_clean.sql | cleaning, deduplication, fact table, costs |
| 02_questions.sql | the 12 business questions |
| index.html | the dashboard (self-contained; can be hosted on GitHub Pages) |

## Assumptions
- `legacy_pos` timestamps are UTC (+5:30 applied); `app` timestamps are IST.
- One row per `order_id`; test and cancelled orders excluded; refunds follow the original order.
- Margin follows `cost_sheet.json`; refunds are not deducted (with them: night −₹34.44, day ₹86.76).

Built with AI assistance (Claude).
