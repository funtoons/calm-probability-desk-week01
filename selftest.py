"""Offline deterministic self-test for Calm Probability Desk."""

from __future__ import annotations

import re

from bind import nonce
from strategy import IDEAS, MAX_BOOK_FRACTION, MAX_ORDER_FRACTION, mppm_gamma10, planned_orders


def main() -> int:
    # Nonce shape and determinism.
    n = nonce("predicted-predictions-week-01", "acct-1", "agt_example")
    assert re.fullmatch(r"mf1:[a-z2-7]{40}", n), n
    assert n == nonce("predicted-predictions-week-01", "acct-1", "agt_example")
    assert n != nonce("predicted-predictions-week-01", "acct-2", "agt_example")

    # Universe sanity: prediction contracts only, unique, sane limits.
    symbols = [i.symbol for i in IDEAS]
    assert len(symbols) == len(set(symbols)) >= 12
    assert all(s.endswith(".POLYMARKET") for s in symbols)
    assert all(0.90 < i.limit_price < 1.0 for i in IDEAS)
    assert all(i.equity_fraction <= MAX_ORDER_FRACTION for i in IDEAS)

    # Plan respects caps at the paper equity the desk started with.
    equity = 100_000.0
    orders = planned_orders(equity)
    assert len(orders) >= 12, len(orders)
    spent = sum(float(o["qty"]) * float(o["limit_price"]) for o in orders)
    assert spent <= equity * MAX_BOOK_FRACTION + 1.0, spent
    assert all(o["asset_class"] == "prediction" for o in orders)
    assert all(float(o["qty"]) >= 5 for o in orders)
    assert orders == planned_orders(equity)  # deterministic
    assert planned_orders(0) == []

    # MPPM: flat is par, steady gains beat one swing of the same total.
    assert abs(mppm_gamma10([0.0] * 8)) < 1e-12
    steady = mppm_gamma10([0.001] * 8)
    swing = mppm_gamma10([0.008] + [0.0] * 7)
    loss = mppm_gamma10([-0.02] + [0.0] * 7)
    assert steady > swing > 0 > loss, (steady, swing, loss)

    print(f"selftest ok: {len(orders)} orders, book ${spent:,.0f} "
          f"({spent / equity:.2%} of equity), steady MPPM {steady:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
