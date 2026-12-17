"""Momentum rotation with drawdown control on the hourly Solana bars replay.

The bot keeps each symbol's close from every bar it has seen and ranks the symbols by a
blended 6, 12 and 24 hour return divided by the volatility of that symbol's hourly
returns, so a fast mover that shakes about does not outrank a steadier one. It holds the
three best symbols whose blended momentum is positive, about 18 percent of equity each,
and it rebalances at most once every six bars and only when the set it wants differs from
the set it holds. A holding is sold when its momentum turns negative or when it is worth
about 7 percent less than it cost, whichever comes first, and no holding is judged before
it has been held a few bars. Sells are sent on the bar the decision is made and the
matching buys on the next bar, because a sell's proceeds cannot fund a buy in the same
reply. Orders decided during the warm up are skipped, symbols without a bar are left out
of the ranking, and nothing is resized once it is held.

A drawdown brake watches equity against its own high: once it is 10 percent below the high
no new position is opened and only exits go out, and buying resumes after equity climbs
back to within 5 percent of that high, so a bad stretch is spent in cash rather than in
fresh positions.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402  (after the sys.path line: -P leaves the script directory off sys.path)

BPS = makefun_bars.BPS
TOP_N = 3
WEIGHT_BPS = 1800
MAX_SLIPPAGE_BPS = 500
REBALANCE_BARS = 6
MIN_HOLD_BARS = 3
STOP_LOSS_BPS = 9300
MIN_BARS = 25
HISTORY = 200
BRAKE_DROP = 0.90
BRAKE_RELEASE = 0.95

closes = {}
entry_bar = {}
last_rebalance = -10**9
pending = None
peak_equity = 0
halted = False


def push(symbol, close, seen):
    hist = closes.get(symbol)
    if hist is None:
        hist = []
        closes[symbol] = hist
    if seen:
        hist.append(close)
    else:
        hist.append(hist[-1] if hist else None)
    if len(hist) > HISTORY:
        del hist[0]


def score_of(hist):
    if len(hist) < MIN_BARS:
        return None
    last = hist[-1]
    if not last:
        return None
    blended = 0.0
    for back, weight in ((6, 0.5), (12, 0.3), (24, 0.2)):
        then = hist[-1 - back]
        if not then:
            return None
        blended += (last / then - 1.0) * weight
    rets = []
    prev = hist[-MIN_BARS]
    for x in hist[-MIN_BARS + 1:]:
        if not prev or not x:
            return None
        rets.append(x / prev - 1.0)
        prev = x
    mean = sum(rets) / len(rets)
    vol = (sum((r - mean) ** 2 for r in rets) / len(rets)) ** 0.5
    if vol < 1e-6:
        vol = 1e-6
    return blended / vol


def brake(state):
    """True while equity sits 10 percent or more under its high, with a 5 percent release."""
    global peak_equity, halted
    if state.equity > peak_equity:
        peak_equity = state.equity
    if peak_equity <= 0:
        return False
    if halted:
        if state.equity * 100 >= peak_equity * int(BRAKE_RELEASE * 100):
            halted = False
    elif state.equity * 100 < peak_equity * int(BRAKE_DROP * 100):
        halted = True
    return halted


def on_batch(state, batch):
    global last_rebalance, pending
    bars = {b["symbol"]: b for b in batch["bars"]}
    for spec in state.hello["symbols"]:
        symbol = spec["symbol"]
        bar = bars.get(symbol)
        push(symbol, int(bar["c"]) if bar is not None else None, bar is not None)

    if state.warming_up:
        return []

    seq = batch["seq"]
    close_of = {}
    scores = {}
    for spec in state.hello["symbols"]:
        symbol = spec["symbol"]
        hist = closes.get(symbol)
        if hist and hist[-1]:
            close_of[symbol] = hist[-1]
            s = score_of(hist)
            if s is not None:
                scores[symbol] = s

    held = state.positions
    orders = []

    for symbol, holding in held.items():
        if holding.qty <= 0 or symbol not in close_of:
            continue
        if seq - entry_bar.get(symbol, seq - MIN_HOLD_BARS - 1) < MIN_HOLD_BARS:
            continue
        s = scores.get(symbol)
        weak = s is not None and s < 0
        losing = state.value(symbol, holding.qty) * BPS < holding.cost * STOP_LOSS_BPS
        if weak or losing:
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            entry_bar.pop(symbol, None)

    brake_on = brake(state)

    if pending is not None:
        room = 0 if brake_on else state.cash
        buys = []
        waiting = []
        for symbol in pending:
            if symbol in held:
                continue
            if symbol not in close_of:
                waiting.append(symbol)
                continue
            want = state.equity * WEIGHT_BPS // BPS
            cap = state.weight_room(symbol)
            if cap < want:
                want = cap
            if want > room:
                want = room
            if want < int(state.hello["fees"]["min_notional_quote_units"]):
                waiting.append(symbol)
                continue
            buys.append({"side": "buy", "symbol": symbol, "notional_quote_units": want,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS})
            entry_bar[symbol] = seq
            room -= want
        pending = waiting or None
        if buys:
            return orders + buys

    if orders:
        last_rebalance = seq
        return orders

    if brake_on:
        return []
    if seq - last_rebalance < REBALANCE_BARS:
        return []

    ranked = sorted((s for s in scores if scores[s] > 0), key=lambda s: (-scores[s], s))
    target = ranked[:TOP_N]
    if set(target) == set(held):
        return []

    selling = False
    for symbol, holding in held.items():
        if symbol not in target and holding.qty > 0:
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            entry_bar.pop(symbol, None)
            selling = True

    last_rebalance = seq
    if selling:
        pending = [s for s in target if s not in held]
        return orders

    room = state.cash
    buys = []
    for symbol in target:
        if symbol in held:
            continue
        want = state.equity * WEIGHT_BPS // BPS
        cap = state.weight_room(symbol)
        if cap < want:
            want = cap
        if want > room:
            want = room
        if want < int(state.hello["fees"]["min_notional_quote_units"]):
            continue
        buys.append({"side": "buy", "symbol": symbol, "notional_quote_units": want,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS})
        entry_bar[symbol] = seq
        room -= want
    return buys


if __name__ == "__main__":
    makefun_bars.run(on_batch)
