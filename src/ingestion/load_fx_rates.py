"""Load daily USD -> INR exchange rates from Open Exchange Rates into fx_rates.

Run from the project root:
    python -m src.ingestion.load_fx_rates --dry-run   # show which dates would be fetched
    python -m src.ingestion.load_fx_rates             # fetch and store

Which dates: every order placement date in fact_orders_aggregate (min..max,
every calendar day in between) that has no rate yet. Re-running only fetches
what is missing, so it is cheap and safe (free plan: 1,000 calls a month).

Why one rate per order date: revenue is converted at the rate of the day the
order was placed, so INR and USD sales can be compared in one currency.

Security: the App ID is read from .env (OPENEXCHANGERATES_APP_ID) and sent in
the Authorization header, never in the URL, so it cannot leak into logs.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from datetime import date, timedelta
from decimal import Decimal

import requests
from dotenv import load_dotenv

from src.utils.db import ENV_FILE, ConfigError, get_engine, load_settings

log = logging.getLogger("load_fx_rates")

API_URL = "https://openexchangerates.org/api/historical/{day}.json"
SOURCE = "openexchangerates"
# Sanity range for 1 USD in INR. Real values in 2025 were around 83-88; a value
# far outside this means a wrong currency or a broken response, not a real rate.
PLAUSIBLE = {("USD", "INR"): (Decimal("50"), Decimal("150"))}


class FxError(RuntimeError):
    """The API refused the request or returned something unusable."""


def load_fx_config(env: dict[str, str] | None = None) -> tuple[str, str, str]:
    """Return (app_id, base, quote) from .env, with clear errors."""
    if env is None:
        load_dotenv(ENV_FILE, override=False)
        env = dict(os.environ)
    app_id = env.get("OPENEXCHANGERATES_APP_ID", "").strip()
    if not app_id or app_id == "your-app-id":
        raise ConfigError(
            "OPENEXCHANGERATES_APP_ID is missing in .env. Create a free App ID at "
            "https://openexchangerates.org/signup/free and add the line "
            "OPENEXCHANGERATES_APP_ID=<your id> to .env (never share it in chat)."
        )
    base = env.get("BASE_CURRENCY", "USD").strip().upper()
    quote = env.get("TARGET_CURRENCY", "INR").strip().upper()
    if base != "USD":
        raise ConfigError("The free Open Exchange Rates plan only supports BASE_CURRENCY=USD.")
    return app_id, base, quote


def date_range(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def fetch_rate(session: requests.Session, day: date, base: str, quote: str, retries: int = 3) -> Decimal:
    """Rate for 1 `base` in `quote` at the end of `day` (UTC), as an exact Decimal."""
    url = API_URL.format(day=day.isoformat())
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(url, params={"symbols": quote}, timeout=20)
        except requests.RequestException as exc:
            if attempt == retries:
                raise FxError(f"{day}: network error: {exc.__class__.__name__}") from exc
            time.sleep(2 * attempt)
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt == retries:
                raise FxError(f"{day}: HTTP {resp.status_code} after {retries} attempts")
            time.sleep(2 * attempt)
            continue
        try:
            body = resp.json(parse_float=Decimal)
        except ValueError as exc:
            raise FxError(f"{day}: response is not JSON (HTTP {resp.status_code})") from exc
        if resp.status_code != 200 or body.get("error"):
            # API errors look like {"error": true, "status": 401, "message": "invalid_app_id", ...}
            raise FxError(f"{day}: API error {body.get('status', resp.status_code)}: "
                          f"{body.get('message', '')} - {body.get('description', '')}".strip())
        if body.get("base") != base or quote not in body.get("rates", {}):
            raise FxError(f"{day}: response has no {base}->{quote} rate")
        rate = Decimal(str(body["rates"][quote]))
        low, high = PLAUSIBLE.get((base, quote), (Decimal("0"), Decimal("Infinity")))
        if not low <= rate <= high:
            raise FxError(f"{day}: implausible {base}->{quote} rate {rate} (expected {low}-{high})")
        return rate
    raise FxError(f"{day}: no response")  # not reached


def make_session(app_id: str) -> requests.Session:
    s = requests.Session()
    s.headers["Authorization"] = f"Token {app_id}"
    return s


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="list missing dates, fetch nothing")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("urllib3").setLevel(logging.WARNING)  # never log request details

    try:
        engine = get_engine(load_settings())
        app_id, base, quote = load_fx_config() if not args.dry_run else ("", "USD", "INR")
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    conn = engine.raw_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT min(order_placement_date), max(order_placement_date) FROM fact_orders_aggregate")
        start, end = cur.fetchone()
        if start is None:
            log.error("fact_orders_aggregate is empty: run the star-schema loader first.")
            return 1
        cur.execute("SELECT rate_date FROM fx_rates WHERE base_currency = %s AND quote_currency = %s "
                    "AND rate_date BETWEEN %s AND %s", (base, quote, start, end))
        have = {r[0] for r in cur.fetchall()}
        missing = [d for d in date_range(start, end) if d not in have]
        log.info("Order dates %s to %s: %d day(s), %d already have a %s->%s rate, %d to fetch.",
                 start, end, (end - start).days + 1, len(have), base, quote, len(missing))
        if args.dry_run or not missing:
            return 0

        session = make_session(app_id)
        fetched: list[tuple] = []
        for day in missing:
            fetched.append((day, base, quote, fetch_rate(session, day, base, quote), SOURCE))
        cur.executemany(
            "INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (rate_date, base_currency, quote_currency) DO NOTHING",
            fetched)
        conn.commit()
        rates = [r[3] for r in fetched]
        log.info("Stored %d rate(s). 1 %s = %s to %s %s.", len(fetched), base, min(rates), max(rates), quote)
        return 0
    except FxError as exc:
        conn.rollback()
        log.error("Nothing stored: %s", exc)
        return 1
    finally:
        conn.close()
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
