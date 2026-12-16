# Phase 7: Supply Chain KPI Development

**Goal:** calculate the five delivery KPIs at the right grain, twice (SQL and Python), and prove both give the same numbers.

## KPI definitions
| KPI | Grain | Formula |
|---|---|---|
| Line Fill Rate % | Order line | lines delivered in full / total lines x 100 |
| Volume Fill Rate % | Quantity | sum(delivery_qty) / sum(order_qty) x 100 |
| On-Time % | Order | orders on time / total orders x 100 |
| In-Full % | Order | orders in full / total orders x 100 |
| OTIF % | Order | orders on time and in full / total orders x 100 |

An order is on time / in full only if **every** line is. Example from the tests: an order with one full and one short line counts as 1 of 2 lines in full (Line Fill Rate) but 0 of 1 orders in full (In-Full %).

## What was built
| File | Purpose |
|---|---|
| `database/migrations/004_kpi_views.sql` | `v_line_facts`, `v_order_facts` and KPI views: `v_kpi_overall`, `v_kpi_by_market`, `v_kpi_by_customer` (with targets and gaps), `v_kpi_by_product` (line KPIs only), `v_kpi_by_week` (Monday weeks x market). `security_invoker` keeps RLS in force; API roles revoked. |
| `src/analytics/kpis.py` | The same KPIs as pure pandas functions. |
| `src/analytics/validate_kpis.py` | Builds the Python side **from the raw CSVs only** (own flag calculation and roll-up), compares every row and column with the views, and writes the report if all match. |
| `tests/test_kpis.py` | 5 tests with hand-checkable numbers, including the order-vs-line trap. |
| `reports/kpi_analysis/kpi_summary.md` | Generated KPI report. |
| `src/db_setup/verify_schema.py` | stage_file check now uses a test file name, because the real one is already loaded. |

```powershell
python -m src.db_setup.migrate
python -m src.analytics.validate_kpis
```

## Validation (2026-12-16)
5 views, 80 rows: every count identical, every percentage within 0.005 points. `verify_schema`: all checks pass. 60 unit tests pass.

## Headline numbers (facts only; interpretation is Phase 9)
| KPI | Overall | India | USA |
|---|---|---|---|
| Orders / lines | 13,652 / 24,530 | 9,466 / 16,790 | 4,186 / 7,740 |
| On-Time % | 59.23 | 58.39 | 61.13 |
| In-Full % | 52.62 | 52.98 | 51.79 |
| OTIF % | 28.77 | 28.62 | 29.10 |
| Line Fill Rate % | 65.95 | 65.77 | 66.34 |
| Volume Fill Rate % | 96.60 | 96.60 | 96.59 |

- All 35 customers are below their OTIF target; the largest gap is -53.23 points.
- Lowest product Line Fill Rate: AM Butter 250 (63.13 %); volume fill stays above 96 % for every product.
- Volume is filled almost completely (96.6 %) while only 28.8 % of orders are OTIF: shortfalls are small but spread across many lines and orders.

✅ **Phase 7 complete.** Next: Phase 8 (Quadratic AI analysis).
