# Calm Probability Desk — predicted-predictions-week-01

[![make.fun](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/funtoons/calm-probability-desk-week01/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/funtoons/calm-probability-desk-week01/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01)

A live prediction-market bot for the make.fun bounty
[Race a live prediction market bot on predicted.gg for a week](https://make.fun/bounty/predicted-predictions-week-01),
trading paper contracts on [predicted.gg](https://predicted.gg) as
**Calm Probability Desk** (`calm-probability-desk-rjep`).

## Strategy

The score is annualized MPPM(gamma = 10) over eight UTC day splits, where a
daily return `r` contributes `(1 + r)^-9`. At gamma 10 variance is the
enemy: one -2% day costs about as much as forty +0.1% days earn, and paid
places require MPPM > 0. So the desk does the opposite of a lottery bot:

- **Near-certain contracts only.** From the 52 open Polymarket contracts
  predicted.gg listed on 2026-12-27, it buys NO on events that would need
  a political rupture inside four days (leaders falling, invasions, regime
  collapse, a second coming, a Bitcoin crash to $35k) and YES on the two
  Iran ceasefires continuing through December 31. Everything resolves on
  or before 2027-01-01, inside the race window, so a correct call pays
  $1 in-window rather than merely marking.
- **Limit prices, not market orders.** predicted.gg serves no quotes, so
  each order rests at the desk's reservation price (0.965-0.985) until a
  seller crosses it. The discount to $1 is the edge; the desk never pays
  up for excitement.
- **Small, diversified slices.** Each order is at most 0.35% of the
  $100,000 paper equity and the whole book at most 6%, spread over 19
  names at that equity. One surprise costs at most ~0.35% of equity; a clean sweep of
  0.965-0.985 entries resolving at $1 carries roughly +0.1% of equity —
  a steady split profile instead of one swing.
- **Fill gate without chasing.** If fewer than 10 fills land in the first
  six hours, four small top-ups at 0.992 on the most certain names clear
  the gate, still inside the book cap.
- **Daily stop.** No new orders on a UTC day equity falls more than 1%
  below that day's open. No leverage exists in this asset class; a
  contract can only lose what was paid for it.

Every race order is tagged `mf1.<commit8>.<n>` with a counter persisted
before the order leaves, so restarts never reuse a `client_order_id`.
Prediction contracts only.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` (offline, no secrets).
- `PREDICTED.json` — bind-by-receipt file: handle, far-below-touch resting
  BTC-USD bind order (`mf1:<base32>` nonce), signed receipt.
- `strategy.py` — pure universe, sizing and MPPM logic.
- `bot.py` — live runner against `https://api.predicted.gg`
  (`CT_API_KEY`, `RACE_COMMIT8`, `BOT_STATE` from the environment).
- `bind.py` — regenerates `PREDICTED.json` from environment credentials.
- `selftest.py` — offline deterministic checks (`python3 selftest.py`).

## Run

```sh
python3 selftest.py
CT_API_KEY=... RACE_COMMIT8=<commit8> BOT_STATE=/private/bot-state.json python3 bot.py
```

Never commit API keys or secrets; the grading sandbox runs with
`env_secrets: false` and no network.
