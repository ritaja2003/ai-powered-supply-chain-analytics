# Phase 6: Date & Currency

**Goal:** every order date has a calendar row and a USD -> INR exchange rate, so India (INR) and USA (USD) sales can be compared in one currency.

## Date dimension
`dim_date` was seeded in Phase 3 (2025-01-01 to 2026-12-31, 730 days: year, quarter, month, ISO week, weekday, weekend flag). Every fact date references it through a foreign key, so no extra work was needed.

## Exchange rates
| File | Purpose |
|---|---|
| `src/ingestion/load_fx_rates.py` | Fetches one USD -> INR rate per calendar day between the first and last order date from the Open Exchange Rates `historical` endpoint and stores it in `fx_rates`. |
| `tests/test_fx_rates.py` | 8 tests with a fake HTTP session (no network, no key). |

- App ID read from `.env` (`OPENEXCHANGERATES_APP_ID`), sent in the `Authorization` header, never in the URL or logs.
- Free plan: base currency USD only, 1,000 calls/month. One run = 78 calls; re-runs fetch only missing days.
- Rates stored as exact decimals; values outside 50-150 INR per USD are rejected; nothing is stored unless every day succeeds.
- Rate convention: `1 base_currency = rate quote_currency` (1 USD = rate INR). INR -> USD = 1 / rate.

```powershell
python -m src.ingestion.load_fx_rates --dry-run
python -m src.ingestion.load_fx_rates
```

## Result (2026-12-16)
| Check | Result |
|---|---|
| Rates stored | 78 (2025-03-01 to 2025-05-17), no duplicates |
| Order dates without a rate | 0 |
| Range | 1 USD = 84.22 to 87.47 INR |
| Monthly average | Mar 86.55, Apr 85.57, May 85.10 |
| Largest day-to-day move | 1.44 % |
| Second run | 0 to fetch |

✅ **Phase 6 complete.** Next: Phase 7 (KPIs in Python and SQL).
