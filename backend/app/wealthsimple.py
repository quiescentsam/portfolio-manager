"""Import a Wealthsimple holdings report (CSV) as a new real portfolio.

The Account Number column is never read or stored. Accounts are kept by their name and type only.
Each position enters the ledger as a buy at its book cost, on the report date, and the stock's
market price is stored as its quote for that day. Only CAD holdings are imported for now.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from app.ledger_service import add_transaction
from app.models import Account, Portfolio, SymbolQuote
from app.money import json_safe
from app.symbols import normalize_stock_symbol
from app.trading import _upsert_snapshot

REQUIRED_COLUMNS = (
    "Account Name",
    "Account Type",
    "Symbol",
    "Name",
    "Security Type",
    "Quantity",
    "Position Direction",
    "Market Price",
    "Market Price Currency",
    "Book Value (CAD)",
    "Book Value Currency (CAD)",
    "Market Value",
    "Market Value Currency",
)
STOCK_SECURITY_TYPES = {"EQUITY", "EXCHANGE_TRADED_FUND"}
AS_OF = re.compile(r"As of (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})")
PRICE_STEP = Decimal("0.000000001")  # book cost per unit is rounded to this, so the ledger cost matches exactly


class WealthsimpleError(ValueError):
    """The file is not a readable holdings report."""


class _Skip(ValueError):
    """One row cannot be imported. The reason is shown to the user."""


def _decimal(raw: str | None, label: str) -> Decimal:
    try:
        return Decimal((raw or "").strip())
    except InvalidOperation:
        raise _Skip(f"{label} is not a number") from None


def parse_holdings(text: str) -> dict:
    """Read the report. Returns the report time, one entry per account, and the rows that were skipped."""
    match = next((m for m in (AS_OF.search(line) for line in text.splitlines()) if m), None)
    if match is None:
        raise WealthsimpleError("No 'As of' date found. This does not look like a Wealthsimple holdings report.")
    report_at = datetime.fromisoformat(f"{match.group(1)} {match.group(2)}")

    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise WealthsimpleError(f"Missing columns: {', '.join(missing)}")

    accounts: dict[str, dict] = {}
    skipped: list[dict] = []
    for line_no, row in enumerate(reader, start=2):
        name = (row.get("Account Name") or "").strip()
        symbol = (row.get("Symbol") or "").strip()
        security = (row.get("Security Type") or "").strip()
        if not name or not (symbol or security):
            continue  # blank line, or the footer whose only cell is the "As of" line
        account = accounts.setdefault(
            name,
            {
                "name": name,
                "type": (row.get("Account Type") or "").strip() or "non-registered",
                "cash": Decimal(0),
                "positions": [],
            },
        )
        try:
            if security == "CURRENCY":
                if symbol.upper() != "CAD" or (row.get("Market Value Currency") or "").strip() != "CAD":
                    raise _Skip("only CAD cash is imported")
                account["cash"] += _decimal(row.get("Market Value"), "Market Value")
                continue
            if (row.get("Position Direction") or "").strip() != "LONG":
                raise _Skip("only long positions are imported")
            if security not in STOCK_SECURITY_TYPES:
                raise _Skip(f"{security or 'unknown'} holdings are not imported yet")
            for column in ("Market Price Currency", "Book Value Currency (CAD)", "Market Value Currency"):
                if (row.get(column) or "").strip() != "CAD":
                    raise _Skip("holdings not in CAD are not imported yet")
            ticker = normalize_stock_symbol(symbol)
            quantity = _decimal(row.get("Quantity"), "Quantity")
            if quantity <= 0:
                raise _Skip("quantity must be above zero")
            book = _decimal(row.get("Book Value (CAD)"), "Book Value (CAD)")
            price = _decimal(row.get("Market Price"), "Market Price")
            market_value = _decimal(row.get("Market Value"), "Market Value")
            account["positions"].append(
                {
                    "symbol": ticker,
                    "name": (row.get("Name") or "").strip(),
                    "quantity": quantity,
                    "book": book,
                    "price": price,
                    "market_value": market_value,
                }
            )
        except _Skip as exc:
            skipped.append({"line": line_no, "symbol": symbol, "reason": str(exc)})

    return {
        "report_at": report_at.isoformat(timespec="minutes"),
        "accounts": list(accounts.values()),
        "skipped": skipped,
    }


def preview(text: str) -> dict:
    """What would be imported, for the user to check before creating the portfolio."""
    parsed = parse_holdings(text)
    return json_safe(
        {
            "report_at": parsed["report_at"],
            "accounts": [
                {
                    "name": a["name"],
                    "type": a["type"],
                    "cash": a["cash"],
                    "positions": [
                        {
                            "symbol": p["symbol"],
                            "name": p["name"],
                            "quantity": p["quantity"],
                            "book_cost": p["book"],
                            "market_price": p["price"],
                            "market_value": p["market_value"],
                        }
                        for p in a["positions"]
                    ],
                }
                for a in parsed["accounts"]
            ],
            "skipped": parsed["skipped"],
        }
    )


def import_holdings(session: Session, name: str, text: str) -> Portfolio:
    """Create a real portfolio from the report. Raises WealthsimpleError if nothing can be imported."""
    parsed = parse_holdings(text)
    accounts = [a for a in parsed["accounts"] if a["cash"] or a["positions"]]
    if not accounts:
        raise WealthsimpleError("No importable holdings or cash in this file.")
    report_at = datetime.fromisoformat(parsed["report_at"])
    day = report_at.date()

    # Each position's unit cost is rounded so that quantity x cost matches the opening balance exactly.
    for a in accounts:
        for p in a["positions"]:
            p["unit_cost"] = (p["book"] / p["quantity"]).quantize(PRICE_STEP)
            p["cost"] = p["quantity"] * p["unit_cost"]
        a["opening"] = a["cash"] + sum((p["cost"] for p in a["positions"]), Decimal(0))
    opening_total = sum((a["opening"] for a in accounts), Decimal(0))

    portfolio = Portfolio(
        name=name,
        kind="real",
        starting_cash=opening_total,
        cash=opening_total,
        start_date=day,
        end_date=None,
        current_date=day,
        position_pct=Decimal("0.10"),
        universe="",
        status="active",
        last_error=None,
    )
    session.add(portfolio)
    session.commit()

    quotes: dict[str, Decimal] = {}
    for a in accounts:
        account = Account(
            portfolio_id=portfolio.id,
            name=a["name"],
            type=a["type"],
            institution=None,
            base_currency="CAD",
        )
        session.add(account)
        session.commit()
        if a["opening"] > 0:
            add_transaction(
                session,
                portfolio.id,
                {
                    "type": "opening_balance",
                    "date": day,
                    "account_id": account.id,
                    "currency": "CAD",
                    "amount": a["opening"],
                },
            )
        for p in a["positions"]:
            add_transaction(
                session,
                portfolio.id,
                {
                    "type": "buy",
                    "date": day,
                    "account_id": account.id,
                    "symbol": p["symbol"],
                    "quantity": p["quantity"],
                    "price": p["unit_cost"],
                    "fee": Decimal(0),
                    "currency": "CAD",
                },
            )
            quotes.setdefault(p["symbol"], p["price"])

    for symbol, price in quotes.items():
        session.add(SymbolQuote(symbol=symbol, as_of=report_at, close=price))
    session.commit()
    # The day's value is the market value, from the quotes just stored (no provider needed).
    _upsert_snapshot(session, portfolio, day, None)
    session.commit()
    return portfolio
