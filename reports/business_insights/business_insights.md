# Business Insights: Delivery Performance, March to mid-May 2025

All numbers come from the validated KPI views (SQL matched by an independent Python
calculation). Period: orders placed 2025-03-01 to 2025-05-17, 13,652 orders, 24,530 order
lines, 35 customers in India (24) and the USA (11). Money in INR; USA prices converted at
the daily USD→INR rate. Statements marked *possible cause* are hypotheses the data cannot
prove on its own.

## 1. Headline: deliveries are reliable in volume, unreliable per order
| KPI | Value |
|---|---|
| Volume Fill Rate | **96.60 %** of ordered units delivered |
| Line Fill Rate | 65.95 % of order lines complete |
| On-Time % (orders) | 59.23 % |
| In-Full % (orders) | 52.62 % |
| **OTIF % (orders)** | **28.77 %** |

Only 1 order in 3.5 arrives both on time and complete, although 96.6 % of the volume arrives.
Shortfalls are frequent but small: 8,353 lines (34 %) were short, by 10.05 % of the ordered
quantity on average, and no line was over-delivered. Each small gap fails the whole order.

## 2. Every customer misses every target
All 35 customers are below their On-Time, In-Full **and** OTIF targets. Average OTIF gap:
India -35.7 points, USA -36.1 points; the closest customer is still 19.8 points short.
India and USA perform almost identically (OTIF 28.62 % vs 29.10 %), so the problem is not
specific to one market.

## 3. Why orders fail: completeness first, then lateness
Of the 9,725 orders that were not OTIF:

| Failure | India | USA | Total | Share |
|---|---|---|---|---|
| Complete but late | 2,306 | 950 | 3,256 | 33 % |
| On time but short | 2,818 | 1,341 | 4,159 | 43 % |
| Late **and** short | 1,633 | 677 | 2,310 | 24 % |

Fixing short shipments alone would lift OTIF more than fixing lateness alone.

## 4. Two distinct customer problem groups
Customer results split into clear patterns rather than one general weakness:

- **Late, but complete** (On-Time about 29 %, In-Full 66-70 %): Lotus Mart, Acclaimed
  Stores, Lidl, Coolblue (several chains have one account per city, e.g. Ahmedabad and
  Vadodara, so a name can appear twice).
- **On time, but short** (On-Time 70-75 %, In-Full 16-17 %): Vijay Stores, Elite Mart,
  Price Rite, Sorefoz Mart. These four have the largest OTIF gaps (-48.8 to -53.2 points).
- **Both**: Fairway Market (USA, OT 29.14 %, IF 22.22 %, OTIF 5.87 %) and one Coolblue and
  one Lotus Mart account (OTIF under 9 %).

*Possible cause:* problems tied to specific customers (delivery routes or slots for the
first group; allocation, order-cutoff or stock-reservation rules for the second) rather than
a company-wide stock shortage. Recommended next step: review the logistics set-up of these
named accounts first.

## 5. Products and categories are not the bottleneck
In-Full by category is nearly flat: Dairy 65.85 %, Food 66.10 %, Beverages 66.19 % of lines
complete; volume fill is 96.6 % in every category, and the lowest product (AM Butter 250)
is at 63.13 %. Dairy carries the largest loss in money (₹22.5M) only because it is 66 % of
all lines. Because no category stands out while customers differ sharply, the data points
to customer-level fulfilment rather than product supply.

## 6. Lateness is short
7,059 order lines were late, by 1.69 days on average and never more than 3 days: 50 % were
one day late, 31 % two days, 19 % three days. *Possible cause:* the agreed dates are tight
relative to actual transit times; a one-day buffer or better dispatch timing could recover
much of On-Time %.

## 7. No trend over time
Weekly OTIF stayed between 27.0 % and 30.6 % for all 12 weeks (On-Time 57.8-61.2 %,
In-Full 48.9-54.5 %). The problem is structural, not seasonal and not getting worse or
better on its own.

## 8. Money at stake
Undelivered quantity was worth **₹33.0M**, 3.44 % of the ₹960.1M ordered over 11 weeks.
USA: ₹18.6M of ₹541.0M; India: ₹14.4M of ₹419.1M. All five largest customers by order
value are in the USA (Foodtown ₹51.3M first), so USA shortfalls weigh more per unit.

## 9. Data quality findings for the business
- The India daily file of 2025-05-17 reported an "On Time" flag that contradicted its own
  dates on 93 of 226 lines (71 orders). The platform recalculates flags from dates and
  quantities and keeps the supplied values for audit; source systems should be checked.
- An AI analysis tool (Quadratic) valued USA orders with INR prices until checked: money
  figures from AI tools need an independent reconciliation, as done here.

## Recommended actions (priority order)
1. **Short shipments:** review allocation and cut-off rules for Vijay Stores, Elite Mart,
   Price Rite and Sorefoz Mart (largest OTIF gaps, In-Full near 17 %).
2. **Late deliveries:** review agreed lead times and dispatch slots for Lotus Mart,
   Acclaimed Stores, Lidl and Coolblue; lateness is 1-3 days.
3. **Fairway Market:** both problems, lowest OTIF (5.87 %) of any customer.
4. **Targets:** current OTIF targets (49-75 %) are far above the 28.77 % actual; set
   intermediate milestones and track weekly with `v_kpi_by_week`.
5. **Source data:** fix the On-Time flag logic in the India daily export.
