# Phase 9: Business Insights

**Goal:** turn the validated KPIs into findings and actions for management, without claims the data cannot support.

Report: [reports/business_insights/business_insights.md](../../reports/business_insights/business_insights.md)

Sources: the KPI views (Phase 7, SQL = Python), `v_fact_summary` (Phase 8) and a few direct counts on the fact tables. Hypotheses are labelled *possible cause*.

Main findings:
1. 96.6 % of volume is delivered but only 28.77 % of orders are OTIF: many small shortfalls (34 % of lines short by about 10 %).
2. All 35 customers miss all three targets; India and USA perform almost the same.
3. Short shipments cause more failed orders (43 %) than lateness (33 %); 24 % fail on both.
4. Two customer groups: late-but-complete vs on-time-but-short; named accounts to review first.
5. Categories and products are flat (65.9-66.2 % In-Full): not the bottleneck.
6. Late deliveries are 1-3 days late (average 1.69).
7. Weekly OTIF flat at 27-31 % for 12 weeks: structural problem.
8. ₹33.0M (3.44 %) of ordered value undelivered; top 5 customers by value are all USA.

✅ **Phase 9 complete (2026-12-16).**
