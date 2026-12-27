"""Live runner for Calm Probability Desk (predicted-predictions-week-01).

Runs on the entrant's own machine against https://api.predicted.gg.
Credentials come from the environment only: CT_API_KEY plus a private
state file path in BOT_STATE (default ./bot-state.json next to this file,
which must live outside the repository when it holds order counters).

Behaviour:
- Places the strategy.plan orders once, each tagged mf1.<commit8>.<n>
  with a monotonically increasing counter persisted in the state file,
  so a restart never reuses a client_order_id or duplicates an order.
- Then polls fills/positions/equity every POLL_SEC seconds (default 900).
- If fewer than 10 fills after ESCALATE_AFTER_SEC (default 6h), it raises
  the four tier-A limits to 0.992 in small size (still tagged, still
  inside the book cap) so the 10-fill gate is met without chasing.
- Daily stop: if equity falls more than DAILY_STOP_FRACTION below the
  day's opening equity, it places no new orders that UTC day.
- Prediction contracts only; it never sends another asset class.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from strategy import DAILY_STOP_FRACTION, IDEAS, planned_orders

BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
COMMIT8 = os.environ.get("RACE_COMMIT8", "")
STATE_PATH = Path(os.environ.get("BOT_STATE", Path(__file__).with_name("bot-state.json")))


def api(method: str, path: str, payload: dict | None = None) -> dict:
    key = os.environ["CT_API_KEY"]
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "Accept": "application/json", "User-Agent": "calm-probability-desk"},
    )
    last: Exception | None = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError:
            raise
        except Exception as exc:  # predicted.gg drops connections now and then
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"api {method} {path} failed after retries: {last}")


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"counter": 0, "placed": {}, "started_at": time.time(), "day_open": {}}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(STATE_PATH)


def place(state: dict, order: dict) -> dict:
    state["counter"] += 1
    tag = f"mf1.{COMMIT8}.{state['counter']}"
    body = {k: order[k] for k in ("symbol", "side", "type", "asset_class", "qty", "limit_price", "time_in_force")}
    body["client_order_id"] = tag
    save_state(state)  # counter is durable before the order leaves
    result = {}
    for attempt in range(4):
        try:
            result = api("POST", "/v1/orders", body)
            break
        except urllib.error.HTTPError as exc:
            if attempt == 3:
                detail = exc.read().decode(errors="replace")[:300]
                print(f"{tag} {body['symbol']} rejected HTTP {exc.code}: {detail}", flush=True)
                state["placed"][body["symbol"]] = {"tag": tag, "error": exc.code}
                save_state(state)
                return {}
            time.sleep(2 * (attempt + 1))
        except Exception as exc:  # transient disconnect: same tag is idempotent
            print(f"{tag} {body['symbol']} transient error, retrying: {exc}", flush=True)
            if attempt == 3:
                # The order may still have been accepted; reconcile on restart
                # from /v1/orders instead of placing a duplicate.
                state["placed"][body["symbol"]] = {"tag": tag, "unknown": True}
                save_state(state)
                return {}
            time.sleep(2 * (attempt + 1))
    state["placed"][body["symbol"]] = {"tag": tag, "qty": body["qty"], "limit_price": body["limit_price"]}
    save_state(state)
    print(f"{tag} {body['symbol']} qty={body['qty']} limit={body['limit_price']} accepted", flush=True)
    return result


def equity() -> float:
    return float(api("GET", "/v1/account").get("equity", 0))


def fills() -> int:
    return len(api("GET", "/v1/fills").get("items", []))


def main() -> int:
    if len(COMMIT8) != 8:
        print("RACE_COMMIT8 must be the first 8 hex chars of the submitted commit", file=sys.stderr)
        return 2
    if not os.environ.get("CT_API_KEY"):
        print("CT_API_KEY is required", file=sys.stderr)
        return 2
    poll = int(os.environ.get("POLL_SEC", "900"))
    escalate_after = int(os.environ.get("ESCALATE_AFTER_SEC", str(6 * 3600)))
    state = load_state()
    save_state(state)

    # Reconcile: any tagged prediction order the server already accepted
    # counts as placed, even if this process died before recording it.
    try:
        for item in api("GET", "/v1/orders").get("items", []):
            tag = str(item.get("client_order_id", ""))
            if item.get("asset_class") == "prediction" and tag.startswith("mf1."):
                state["placed"].setdefault(item["symbol"], {"tag": tag, "reconciled": True})
                counter = tag.rsplit(".", 1)[-1]
                if counter.isdigit():
                    state["counter"] = max(state["counter"], int(counter))
        save_state(state)
    except Exception as exc:
        print(f"reconcile error: {exc}", flush=True)
    eq = equity()
    print(f"start equity={eq:.2f} fills={fills()} placed={len(state['placed'])}", flush=True)
    for order in planned_orders(eq):
        if order["symbol"] not in state["placed"]:
            place(state, order)
            time.sleep(1)

    escalated = bool(state.get("escalated"))
    while True:
        time.sleep(poll)
        try:
            eq = equity()
            n_fills = fills()
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            state["day_open"].setdefault(today, eq)
            save_state(state)
            print(f"{today} equity={eq:.2f} fills={n_fills}", flush=True)
            day_open = state["day_open"][today]
            if day_open and eq < day_open * (1 - DAILY_STOP_FRACTION):
                print("daily stop hit; no new orders today", flush=True)
                continue
            if not escalated and n_fills < 10 and time.time() - state["started_at"] > escalate_after:
                # Small top-ups on the four most certain names at 0.992.
                for idea in IDEAS[:4]:
                    place(state, {"symbol": idea.symbol, "side": "buy", "type": "limit",
                                  "asset_class": "prediction", "qty": "120",
                                  "limit_price": "0.992", "time_in_force": "gtc"})
                    time.sleep(1)
                escalated = True
                state["escalated"] = True
                save_state(state)
        except Exception as exc:  # keep racing through transient API errors
            print(f"poll error: {exc}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
