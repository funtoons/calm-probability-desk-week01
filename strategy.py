"""Calm Probability Desk: pure strategy logic for predicted-predictions-week-01.

Score is annualized MPPM(gamma=10) over eight UTC day splits.  With gamma
that high the variance term dominates: for a daily return r the split factor
is (1+r)**-9, so one -2% day costs roughly as much as forty +0.1% days earn.
The desk therefore buys only near-certain binary contracts, in many small
uncorrelated slices, at limit prices that already discount the outcome.

Universe (chosen 2026-12-27 from the 52 open Polymarket contracts listed by
predicted.gg): NO contracts on events that would need a political rupture
inside four days (leaders falling, invasions, regime collapse, a second
coming) plus NO on a Bitcoin crash to $35k by year end, and YES on the two
ceasefires continuing through December 31.  Each resolves on or before
2027-01-01, inside the race window, so a correct call pays $1 in-window
instead of merely marking.

Sizing: every order is capped at 0.35% of equity and the whole book at 6%
of equity, spread over at least a dozen names, so a single surprise costs
at most ~0.35% of equity (split factor ~1.032) while the carry on a dozen
0.96-0.985 entries resolving at $1 is a steady +0.06..0.12% of equity.
No leverage exists in this asset class; a contract can only lose its price.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Idea:
    symbol: str
    limit_price: float
    equity_fraction: float
    thesis: str


# Limit prices are the desk's reservation prices, not market quotes:
# predicted.gg serves no quotes, so each order rests until a seller crosses
# it.  Tier A (0.985) is sized to fill and clear the 10-fill gate; tier B
# (0.96-0.975) only fills on a discount.
IDEAS: tuple[Idea, ...] = (
    Idea("WILL_JESUS_CHRIST_RETURN_BEFORE_2027_NO.POLYMARKET", 0.985, 0.0035,
         "No second coming scheduled before 2027."),
    Idea("TRUMP_OUT_AS_PRESIDENT_BEFORE_2027_NO.POLYMARKET", 0.985, 0.0035,
         "Four days is too short for removal, resignation or worse."),
    Idea("PUTIN_OUT_BEFORE_2027_346_NO.POLYMARKET", 0.985, 0.0035,
         "Entrenched leader, four-day window."),
    Idea("XI_JINPING_OUT_BEFORE_2027_NO.POLYMARKET", 0.985, 0.0035,
         "Entrenched leader, four-day window."),
    Idea("JENSEN_HUANG_ANNOUNCED_RESIGNATION_OR_REM_0557755C_NO.POLYMARKET", 0.975, 0.0035,
         "No board process completes in four days."),
    Idea("PETE_HEGSETH_OUT_AS_SECRETARY_OF_DEFENSE_729EE4F1_NO.POLYMARKET", 0.965, 0.0030,
         "Cabinet exits take longer than the window, usually."),
    Idea("WILL_THE_IRANIAN_REGIME_FALL_BY_THE_END_OF_2026_NO.POLYMARKET", 0.975, 0.0035,
         "Regimes rarely fall on a four-day fuse."),
    Idea("WILL_THE_US_INVADE_IRAN_BEFORE_2027_NO.POLYMARKET", 0.975, 0.0035,
         "An invasion needs visible staging first."),
    Idea("WILL_THE_US_INVADE_CUBA_IN_2026_NO.POLYMARKET", 0.975, 0.0035,
         "An invasion needs visible staging first."),
    Idea("US_STRIKE_ON_CUBA_BY_DECEMBER_31_NO.POLYMARKET", 0.965, 0.0030,
         "Strike rhetoric is not a strike."),
    Idea("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET", 0.975, 0.0035,
         "Regimes rarely fall on a four-day fuse."),
    Idea("MIGUEL_DAZ_CANEL_OUT_AS_LEADER_OF_CUBA_BY_ACF2C3B8_NO.POLYMARKET", 0.975, 0.0030,
         "No succession signal inside four days."),
    Idea("HOUTHIS_CAPTURE_TAIZ_CITY_BY_DECEMBER_31_NO.POLYMARKET", 0.965, 0.0030,
         "A city capture in four days is a stretch."),
    Idea("RUSSIA_X_UKRAINE_CEASEFIRE_BY_DECEMBER_31_2026_NO.POLYMARKET", 0.965, 0.0030,
         "No signed ceasefire is expected this week."),
    Idea("CLARITY_ACT_SIGNED_INTO_LAW_IN_2026_NO.POLYMARKET", 0.975, 0.0035,
         "Congress does not sign bills over the holidays."),
    Idea("WILL_BITCOIN_DIP_TO_35000_BY_DECEMBER_31_E4B4F639_NO.POLYMARKET", 0.965, 0.0030,
         "A crash to $35k in four days needs a catalyst."),
    Idea("CUBA_LEADER_MIGUEL_DIAZ_CANEL_IN_US_CUSTO_C97F6E2D_NO.POLYMARKET", 0.975, 0.0030,
         "Custody in four days would need an operation already visible."),
    Idea("WILL_VARIATIONAL_LAUNCH_A_TOKEN_BY_DECEMB_9D1915F1_NO.POLYMARKET", 0.965, 0.0030,
         "Token launches slip past year end more often than not."),
    Idea("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET", 0.965, 0.0030,
         "Ceasefires that held this long usually hold four more days."),
    Idea("US_X_IRAN_EFFECTIVE_CEASEFIRE_CONTINUES_378A9D4E_YES.POLYMARKET", 0.965, 0.0030,
         "Ceasefires that held this long usually hold four more days."),
)

MAX_ORDER_FRACTION = 0.0035
MAX_BOOK_FRACTION = 0.06
MIN_QTY = 5.0
DAILY_STOP_FRACTION = 0.01


def planned_orders(equity: float) -> list[dict]:
    """Deterministic order plan for a given equity, capped by the book limit."""
    if equity <= 0:
        return []
    orders: list[dict] = []
    spent = 0.0
    for idea in IDEAS:
        fraction = min(idea.equity_fraction, MAX_ORDER_FRACTION)
        budget = equity * fraction
        if spent + budget > equity * MAX_BOOK_FRACTION:
            budget = equity * MAX_BOOK_FRACTION - spent
        if budget <= 0:
            break
        qty = int(budget / idea.limit_price)
        if qty < MIN_QTY:
            continue
        spent += qty * idea.limit_price
        orders.append({
            "symbol": idea.symbol,
            "side": "buy",
            "type": "limit",
            "asset_class": "prediction",
            "qty": str(qty),
            "limit_price": f"{idea.limit_price:.3f}",
            "time_in_force": "gtc",
            "thesis": idea.thesis,
        })
    return orders


def mppm_gamma10(daily_returns: list[float]) -> float:
    """Annualized MPPM(gamma=10), risk-free rate zero, 365 periods/year."""
    import math

    if not daily_returns:
        return 0.0
    total = sum((1.0 + r) ** -9 for r in daily_returns)
    return (365.0 / -9.0) * math.log(total / len(daily_returns))
