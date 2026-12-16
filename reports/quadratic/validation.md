# Quadratic AI: answers checked against the answer key

Quadratic connected to Supabase with the read-only login (`quadratic_reader`, member of
`kpi_reader`) and queried `v_fact_summary`. Its answers to the course prompts were compared
with [answer_key.md](answer_key.md), which was computed twice (SQL and Python) and agrees.
Screenshots: [docs/screenshots/quadratic/](../../docs/screenshots/quadratic/).

| # | Prompt | Result | Detail |
|---|---|---|---|
| 1 | 7 KPIs | ✅ Exact | 24,530 lines, LIFR 65.95 %, VOFR 96.60 %, 13,652 orders, OT 59.23 %, IF 52.62 %, OTIF 28.77 %. Order KPIs counted orders, not lines. ([screenshot](../../docs/screenshots/quadratic/01_kpis.png)) |
| 2 | Top 5 customers by order value | ❌ Wrong ranking | Quadratic ranked Propel Mart first (₹18.7M). Correct: Foodtown ₹51.3M, and all top 5 are USA customers. Per-customer OT/IF/OTIF % were correct. ([screenshot](../../docs/screenshots/quadratic/02_top5_customers_by_value.png)) |
| 3 | Top 5 customers in India | ✅ Exact | Same customers, values and percentages (one row unformatted: 0.6848 = 68.48 %). ([screenshot](../../docs/screenshots/quadratic/03_top5_india_customers.png)) |
| 4 | Revenue loss from undelivered quantity | ⚠️ Share right, amounts wrong | 3.44 % matches; Quadratic: ₹21.1M of ₹614.1M, correct: ₹33.0M of ₹960.1M. Its extra counts were correct (8,353 short lines, 6,469 orders not in full). ([screenshot](../../docs/screenshots/quadratic/04_revenue_loss_undelivered.png)) |
| 5 | OTIF discrepancies | Not captured | Expected: Price Rite -53.23 pts (see answer key). |
| 6 | In-Full rate by category | ✅ Rates exact | Dairy 65.85 %, Food 66.10 %, Beverages 66.19 %; undelivered ₹ column has the same price error as #4. ([screenshot](../../docs/screenshots/quadratic/05_in_full_by_category.png)) |
| 7 | Average delay | Not captured | Expected: 1.69 days (max 3). |

## Root cause of the differences
Quadratic valued **USA orders with the INR price list** instead of `price_USD × USD→INR rate`
(the course formula). Recomputing with INR prices for every customer reproduces its numbers
exactly: total ₹614,134,115, loss ₹21,139,555, Foodtown ₹18,469,176.

## Lesson
The AI got every count, rate and percentage right, but silently picked the wrong price list
for one market. Monetary answers from an AI tool need an independent check; here the
SQL + Python answer key caught it. Fix prompt: "USA customers (currency USD) must be valued
with price_USD × the USD→INR rate of the order date; use total_amount_inr and
undelivered_amount_inr from v_fact_summary."
