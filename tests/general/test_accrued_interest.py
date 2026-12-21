"""A CGT-exempt gilt trades at a dirty price, and that is not a discrepancy."""

from __future__ import annotations

import datetime as dt
import logging
from typing import TYPE_CHECKING

import pytest

from cgt_calc.exceptions import CalculatedAmountDiscrepancyError
from cgt_calc.model import ActionType

from .calc_test_data import GBP, transaction
from .test_calc import create_calculator, get_report

if TYPE_CHECKING:
    from cgt_calc.model import BrokerTransaction

GILT = "TN28"
BUY_DAY = dt.date(2024, 6, 15)
SELL_DAY = dt.date(2024, 8, 25)


def dirty_price_round_trip() -> list[BrokerTransaction]:
    """Trade the gilt at a dirty price: the cash carries accrued interest."""
    return [
        # 100 x 0.94 = 94.00 clean, 95.04 paid: 1.04 of accrued interest.
        transaction(BUY_DAY, ActionType.BUY, GILT, 100, 0.94, 0, -95.04, GBP),
        # 100 x 0.95 = 95.00 clean, 95.20 received: 0.20 of accrued interest.
        transaction(SELL_DAY, ActionType.SELL, GILT, 100, 0.95, 0, 95.20, GBP),
    ]


def test_accrued_interest_on_exempt_trades_is_noted_not_refused(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A gilt's dirty-price cash amounts are accepted, the accrued interest logged.

    The supplied amounts stand rather than the calculated ones: the gain is
    exempt either way, and the cash has to reconcile.
    """
    calculator = create_calculator(
        tax_year=2024, balance_check=False, cgt_exempt_tickers=[GILT]
    )
    with caplog.at_level(logging.WARNING, logger="cgt_calc.ingestion"):
        report = get_report(calculator, dirty_price_round_trip())

    assert report.disposal_count == 0
    assert report.exempt_disposal_count == 1
    assert (
        "Accrued interest of 1.04 GBP in the purchase of exempt security TN28 on "
        "2024-06-15: supplied=-95.04, calculated=-94.00."
    ) in caplog.text
    assert (
        "Accrued interest of 0.20 GBP in the sale of exempt security TN28 on "
        "2024-08-25: supplied=95.20, calculated=95.00."
    ) in caplog.text
    assert "Amount discrepancy" not in caplog.text


def test_dirty_price_purchase_is_still_refused_when_not_exempt() -> None:
    """Only an exempt security may pay more than nominal times price."""
    calculator = create_calculator(tax_year=2024, balance_check=False)
    with pytest.raises(CalculatedAmountDiscrepancyError):
        get_report(calculator, dirty_price_round_trip())
