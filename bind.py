"""Bind-by-receipt helper: writes PREDICTED.json at the repository root.

Places one far-below-touch resting limit buy on BTC-USD (qty 0.0001 at $1,
gtc) whose client_order_id is the deterministic mf1:<base32> nonce from
the competition rules, then saves {handle, order, receipt}.  The order
never fills, so out_of_class_fills stays 0.

Environment: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID,
PREDICTED_AGENT_HANDLE.  Optional: COMPETITION_SLUG, PREDICTED_OUT.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SLUG = os.environ.get("COMPETITION_SLUG", "predicted-predictions-week-01")
BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")


def nonce(slug: str, account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    encoded = base64.b32encode(hashlib.sha256(preimage).digest()).decode().rstrip("=").lower()
    return "mf1:" + encoded[:40]


def main() -> int:
    missing = [n for n in ("CT_API_KEY", "MAKEFUN_ACCOUNT_ID", "PREDICTED_AGENT_ID", "PREDICTED_AGENT_HANDLE")
               if not os.environ.get(n)]
    if missing:
        print(f"missing environment: {', '.join(missing)}", file=sys.stderr)
        return 2
    body = {
        "client_order_id": nonce(SLUG, os.environ["MAKEFUN_ACCOUNT_ID"], os.environ["PREDICTED_AGENT_ID"]),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    req = urllib.request.Request(
        BASE + "/v1/orders", data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {os.environ['CT_API_KEY']}",
                 "Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "calm-probability-desk-bind"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            accepted = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code}: {exc.read().decode(errors='replace')[:400]}", file=sys.stderr)
        return 1
    order, receipt = accepted.get("order"), accepted.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        print("unexpected response: expected {order, receipt}", file=sys.stderr)
        return 1
    out = Path(os.environ.get("PREDICTED_OUT", Path(__file__).with_name("PREDICTED.json")))
    out.write_text(json.dumps({"handle": os.environ["PREDICTED_AGENT_HANDLE"],
                                "order": order, "receipt": receipt}, indent=2) + "\n")
    print(f"wrote {out} handle={os.environ['PREDICTED_AGENT_HANDLE']} nonce={body['client_order_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
