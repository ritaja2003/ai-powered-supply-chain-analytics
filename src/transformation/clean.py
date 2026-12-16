"""Clean and validate raw supply chain data before it is loaded.

One code path for both sources:
  * historical CSVs (read with dtype=str), and
  * n8n staging tables (stg_*, every column TEXT).

`validate_*` functions inspect the RAW text and return a list of problems
(empty list = valid). `clean_*` functions convert valid raw text into the
column names and types of the star schema. Keeping the two apart means a bad
file is described precisely ("3 dates not DD-MM-YYYY") instead of failing
with a type error halfway through a load.

All functions are pure (DataFrame in, DataFrame or list out): no database,
no files, so they are unit tested in tests/test_clean.py.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from src.utils.data_quality import DATE_FORMAT, date_parse_failures, duplicate_counts, orphan_keys

# ── Column contracts ────────────────────────────────────────────────────────
# Raw column names AFTER normalize_headers() (lower case, spaces -> "_",
# "%" -> "_pct"). Both CSV headers and staging columns end up like this.

CUSTOMER_COLUMNS = ["customer_id", "customer_name", "city", "currency"]
PRODUCT_COLUMNS = ["product_name", "product_id", "category", "price_inr", "price_usd"]
TARGET_COLUMNS = ["customer_id", "ontime_target_pct", "infull_target_pct", "otif_target_pct"]
ORDER_COLUMNS = ["order_id", "customer_id", "order_placement_date", "on_time", "in_full", "otif"]
LINE_COLUMNS = [
    "order_id", "order_placement_date", "customer_id", "product_id", "order_qty",
    "agreed_delivery_date", "actual_delivery_date", "delivery_qty",
    "in_full", "on_time", "on_time_in_full",
]

VALID_CURRENCIES = {"INR", "USD"}
MARKET_CURRENCY = {"India": "INR", "USA": "USD"}
CATEGORY_FIXES = {"beverages": "Beverages", "dairy": "Dairy", "food": "Food"}
VALID_CATEGORIES = set(CATEGORY_FIXES.values())
FLAG_VALUES = {"0", "1"}


def normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    """'On Time In Full' -> 'on_time_in_full', 'ontime_target%' -> 'ontime_target_pct', 'price_INR' -> 'price_inr'."""
    def norm(name: str) -> str:
        name = name.strip().lower().replace("%", "_pct")
        return re.sub(r"\s+", "_", name)
    return df.rename(columns={c: norm(c) for c in df.columns})


def _strip(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace in every text cell; blank strings become missing values."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object:
            out[col] = out[col].str.strip().replace("", pd.NA)
    return out


# ── Validation helpers (raw text in, problem descriptions out) ──────────────

def _missing_columns(df: pd.DataFrame, required: list[str]) -> list[str]:
    missing = [c for c in required if c not in df.columns]
    return [f"missing columns: {', '.join(missing)}"] if missing else []


def _nulls(df: pd.DataFrame, columns: list[str]) -> list[str]:
    return [f"{int(n)} empty value(s) in {c}" for c in columns if (n := df[c].isna().sum())]


def _not_integer(df: pd.DataFrame, columns: list[str]) -> list[str]:
    problems = []
    for c in columns:
        bad = df[c].notna() & ~df[c].astype("string").str.fullmatch(r"-?\d+", na=False)
        if bad.any():
            problems.append(f"{int(bad.sum())} non-integer value(s) in {c} (e.g. {df.loc[bad, c].iloc[0]!r})")
    return problems


def _not_number(df: pd.DataFrame, columns: list[str]) -> list[str]:
    problems = []
    for c in columns:
        bad = df[c].notna() & pd.to_numeric(df[c], errors="coerce").isna()
        if bad.any():
            problems.append(f"{int(bad.sum())} non-numeric value(s) in {c} (e.g. {df.loc[bad, c].iloc[0]!r})")
    return problems


def _bad_dates(df: pd.DataFrame, columns: list[str]) -> list[str]:
    return [
        f"{n} value(s) in {c} are not dates in DD-MM-YYYY format"
        for c in columns if (n := date_parse_failures(df[c], DATE_FORMAT))
    ]


def _bad_flags(df: pd.DataFrame, columns: list[str]) -> list[str]:
    return [
        f"{int(n)} value(s) in {c} are not 0 or 1"
        for c in columns if (n := (df[c].notna() & ~df[c].isin(FLAG_VALUES)).sum())
    ]


def _duplicate_keys(df: pd.DataFrame, key: list[str]) -> list[str]:
    n = duplicate_counts(df, key)["duplicate_keys"]
    return [f"{n} duplicate key(s) on ({', '.join(key)})"] if n else []


def _orphans(child: pd.Series, parent: set, label: str) -> list[str]:
    missing = orphan_keys(child.astype("string"), pd.Series(sorted(parent), dtype="string"))
    if not missing:
        return []
    sample = ", ".join(sorted(missing)[:5])
    return [f"{len(missing)} unknown {label}(s): {sample}"]


def _basic(df: pd.DataFrame, required: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Header normalisation + column presence + empty values. Returns the stripped frame."""
    df = _strip(normalize_headers(df))
    problems = _missing_columns(df, required)
    if not problems:
        problems += _nulls(df, required)
    return df, problems


# ── Dimensions ──────────────────────────────────────────────────────────────

def validate_customers(raw: pd.DataFrame) -> list[str]:
    df, problems = _basic(raw, CUSTOMER_COLUMNS)
    if problems:
        return problems
    problems += _not_integer(df, ["customer_id"])
    problems += _duplicate_keys(df, ["customer_id"])
    bad = ~df["currency"].str.upper().isin(VALID_CURRENCIES)
    if bad.any():
        problems.append(f"{int(bad.sum())} currency value(s) not in {sorted(VALID_CURRENCIES)}")
    return problems


def clean_customers(raw: pd.DataFrame) -> pd.DataFrame:
    df = _strip(normalize_headers(raw))[CUSTOMER_COLUMNS].copy()
    df["customer_id"] = df["customer_id"].astype(int)
    df["currency"] = df["currency"].str.upper()
    return df


def validate_products(raw: pd.DataFrame) -> list[str]:
    df, problems = _basic(raw, PRODUCT_COLUMNS)
    if problems:
        return problems
    problems += _not_integer(df, ["product_id"])
    problems += _not_number(df, ["price_inr", "price_usd"])
    problems += _duplicate_keys(df, ["product_id"])
    problems += _duplicate_keys(df, ["product_name"])
    unknown = ~df["category"].str.lower().isin(CATEGORY_FIXES)
    if unknown.any():
        problems.append(f"unknown categor(ies): {', '.join(sorted(df.loc[unknown, 'category'].unique()))}")
    if not problems:
        for c in ["price_inr", "price_usd"]:
            if (pd.to_numeric(df[c]) <= 0).any():
                problems.append(f"{c} must be > 0")
    return problems


def _money(value: str) -> Decimal:
    """Exact 2-decimal money value (finding F7: never float for money)."""
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def clean_products(raw: pd.DataFrame) -> pd.DataFrame:
    df = _strip(normalize_headers(raw))[PRODUCT_COLUMNS].copy()
    df["product_id"] = df["product_id"].astype(int)
    df["category"] = df["category"].str.lower().map(CATEGORY_FIXES)  # 'beverages' -> 'Beverages'
    df["price_inr"] = df["price_inr"].map(_money)
    df["price_usd"] = df["price_usd"].map(_money)
    return df[["product_id", "product_name", "category", "price_inr", "price_usd"]]


def validate_targets(raw: pd.DataFrame, known_customers: set[int]) -> list[str]:
    df, problems = _basic(raw, TARGET_COLUMNS)
    if problems:
        return problems
    problems += _not_integer(df, ["customer_id"])
    pct = TARGET_COLUMNS[1:]
    problems += _not_number(df, pct)
    problems += _duplicate_keys(df, ["customer_id"])
    if not problems:
        out_of_range = ((df[pct].apply(pd.to_numeric) < 0) | (df[pct].apply(pd.to_numeric) > 100)).sum().sum()
        if out_of_range:
            problems.append(f"{int(out_of_range)} target value(s) outside 0-100")
        problems += _orphans(df["customer_id"], {str(c) for c in known_customers}, "customer_id")
    return problems


def clean_targets(raw: pd.DataFrame) -> pd.DataFrame:
    df = _strip(normalize_headers(raw))[TARGET_COLUMNS].copy()
    df["customer_id"] = df["customer_id"].astype(int)
    for c in TARGET_COLUMNS[1:]:
        df[c] = df[c].map(_money)
    return df


# ── Facts ───────────────────────────────────────────────────────────────────

def validate_orders(
    raw: pd.DataFrame,
    known_customers: dict[int, str],
    market: str | None = None,
) -> list[str]:
    """Check an aggregate (order-level) file.

    known_customers maps customer_id -> currency. If `market` is given
    (daily files), every customer must bill in that market's currency.
    """
    df, problems = _basic(raw, ORDER_COLUMNS)
    if problems:
        return problems
    problems += _not_integer(df, ["customer_id"])
    problems += _bad_dates(df, ["order_placement_date"])
    problems += _bad_flags(df, ["on_time", "in_full", "otif"])
    problems += _duplicate_keys(df, ["order_id"])
    if problems:
        return problems
    problems += _orphans(df["customer_id"], {str(c) for c in known_customers}, "customer_id")
    if market and not problems:
        expected = MARKET_CURRENCY[market]
        wrong = {c for c in df["customer_id"].astype(int) if known_customers[c] != expected}
        if wrong:
            problems.append(
                f"{len(wrong)} customer(s) do not bill in {expected} for market {market}: "
                + ", ".join(map(str, sorted(wrong)[:5]))
            )
    return problems


def clean_orders(raw: pd.DataFrame) -> pd.DataFrame:
    df = _strip(normalize_headers(raw))[ORDER_COLUMNS].copy()
    out = pd.DataFrame({
        "order_id": df["order_id"],
        "customer_id": df["customer_id"].astype(int),
        "order_placement_date": pd.to_datetime(df["order_placement_date"], format=DATE_FORMAT).dt.date,
        "src_on_time": df["on_time"] == "1",
        "src_in_full": df["in_full"] == "1",
        "src_otif": df["otif"] == "1",
    })
    return out


def validate_lines(
    raw: pd.DataFrame,
    known_customers: set[int],
    known_products: set[int],
    known_orders: dict[str, tuple[int, str]],
) -> list[str]:
    """Check an order-line file.

    known_orders maps order_id -> (customer_id, placement date as DD-MM-YYYY)
    for every order the lines may belong to (already loaded or in the same
    batch). A line must agree with its order header (finding D5).
    """
    df, problems = _basic(raw, LINE_COLUMNS)
    if problems:
        return problems
    problems += _not_integer(df, ["customer_id", "product_id", "order_qty", "delivery_qty"])
    problems += _bad_dates(df, ["order_placement_date", "agreed_delivery_date", "actual_delivery_date"])
    problems += _bad_flags(df, ["in_full", "on_time", "on_time_in_full"])
    problems += _duplicate_keys(df, ["order_id", "product_id"])
    if problems:
        return problems

    problems += _orphans(df["customer_id"], {str(c) for c in known_customers}, "customer_id")
    problems += _orphans(df["product_id"], {str(p) for p in known_products}, "product_id")
    problems += _orphans(df["order_id"], set(known_orders), "order_id (no order header)")
    if (df["order_qty"].astype(int) <= 0).any():
        problems.append(f"{int((df['order_qty'].astype(int) <= 0).sum())} line(s) with order_qty <= 0")
    if (df["delivery_qty"].astype(int) < 0).any():
        problems.append(f"{int((df['delivery_qty'].astype(int) < 0).sum())} line(s) with negative delivery_qty")
    placed = pd.to_datetime(df["order_placement_date"], format=DATE_FORMAT)
    agreed = pd.to_datetime(df["agreed_delivery_date"], format=DATE_FORMAT)
    if (agreed < placed).any():
        problems.append(f"{int((agreed < placed).sum())} line(s) agreed for delivery before the order date")
    if problems:
        return problems

    header = df["order_id"].map(known_orders)
    wrong_customer = df["customer_id"].astype(int) != header.map(lambda h: h[0])
    wrong_date = df["order_placement_date"] != header.map(lambda h: h[1])
    if wrong_customer.any():
        problems.append(f"{int(wrong_customer.sum())} line(s) with a customer_id different from their order")
    if wrong_date.any():
        problems.append(f"{int(wrong_date.sum())} line(s) with a placement date different from their order")
    return problems


def clean_lines(raw: pd.DataFrame) -> pd.DataFrame:
    df = _strip(normalize_headers(raw))[LINE_COLUMNS].copy()
    def to_date(c: str) -> pd.Series:
        return pd.to_datetime(df[c], format=DATE_FORMAT).dt.date
    return pd.DataFrame({
        "order_id": df["order_id"],
        "product_id": df["product_id"].astype(int),
        "customer_id": df["customer_id"].astype(int),
        "order_placement_date": to_date("order_placement_date"),
        "agreed_delivery_date": to_date("agreed_delivery_date"),
        "actual_delivery_date": to_date("actual_delivery_date"),
        "order_qty": df["order_qty"].astype(int),
        "delivery_qty": df["delivery_qty"].astype(int),
        "src_on_time": df["on_time"] == "1",
        "src_in_full": df["in_full"] == "1",
        "src_otif": df["on_time_in_full"] == "1",
    })


def calc_line_flags(lines: pd.DataFrame) -> pd.DataFrame:
    """Python's own calculation of the delivery flags from a cleaned line frame (finding F4).

    The database computes the same flags as generated columns; the loader
    compares the two so the rule is verified by two independent implementations.
    """
    on_time = lines["actual_delivery_date"] <= lines["agreed_delivery_date"]
    in_full = lines["delivery_qty"] >= lines["order_qty"]
    return pd.DataFrame({"on_time": on_time, "in_full": in_full, "otif": on_time & in_full}, index=lines.index)


def order_lookup(orders_raw: pd.DataFrame) -> dict[str, tuple[int, str]]:
    """order_id -> (customer_id, placement date text) from a raw, valid aggregate frame."""
    df = _strip(normalize_headers(orders_raw))
    return {
        o: (int(c), d)
        for o, c, d in zip(df["order_id"], df["customer_id"], df["order_placement_date"])
    }
