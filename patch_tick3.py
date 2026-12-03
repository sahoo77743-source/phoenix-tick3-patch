#!/usr/bin/env python3
"""Snap the profit-lock prices onto the exchange tick and send them as text."""
import os
import shutil
import py_compile

TARGET = "main.py"
BACKUP = "main.py.bak_tick3"
MARK = "tick text"

OLD = """    order = None
    for attempt in (1, 2):
        try:
            order = await client.futures_create_order(
                symbol=symbol,
                side=\"SELL\" if side == \"BUY\" else \"BUY\",
                type=\"STOP\",
                stopPrice=trigger,
                price=limit_px,
                quantity=qty,
                reduceOnly=True,
                timeInForce=\"GTC\",
                workingType=\"CONTRACT_PRICE\",
            )
            break
        except Exception as e:
            if attempt == 1 and tick > 0 and \"-4014\" in str(e):
                limit_px = await adjust_price(limit_px - tick if side == \"BUY\" else limit_px + tick, symbol)
                logger.info(f\"\U0001f4cf tick retry {symbol} | trigger={trigger:.8g} limit={limit_px:.8g}\")
                continue
            logger.warning(f\"\u26a0\ufe0f profit stop not placed {symbol} | old stop left live | {e}\")
            return None
"""

NEW = """    order = None
    # tick text: prices are snapped to the exchange step and sent as text, not a float
    prec = await get_symbol_precision(symbol)
    tick_d = prec.get(\"tick_size\") or Decimal(\"0.00000001\")
    if not isinstance(tick_d, Decimal):
        tick_d = Decimal(str(tick_d))
    if tick_d <= 0:
        tick_d = Decimal(\"0.00000001\")
    step_d = prec.get(\"step_size\") or Decimal(\"0.00000001\")
    if not isinstance(step_d, Decimal):
        step_d = Decimal(str(step_d))
    if side == \"BUY\":
        trig_d = Decimal(str(trigger)).quantize(tick_d, rounding=ROUND_UP)
        lim_d = Decimal(str(limit_px)).quantize(tick_d, rounding=ROUND_DOWN)
        if lim_d >= trig_d:
            lim_d = trig_d - tick_d
    else:
        trig_d = Decimal(str(trigger)).quantize(tick_d, rounding=ROUND_DOWN)
        lim_d = Decimal(str(limit_px)).quantize(tick_d, rounding=ROUND_UP)
        if lim_d <= trig_d:
            lim_d = trig_d + tick_d
    qty_d = Decimal(str(qty)).quantize(step_d, rounding=ROUND_DOWN)
    if trig_d <= 0 or lim_d <= 0 or qty_d <= 0:
        return None
    for attempt in range(1, 5):
        trig_s = format(trig_d, \"f\")
        lim_s = format(lim_d, \"f\")
        try:
            order = await client.futures_create_order(
                symbol=symbol,
                side=\"SELL\" if side == \"BUY\" else \"BUY\",
                type=\"STOP\",
                stopPrice=trig_s,
                price=lim_s,
                quantity=format(qty_d, \"f\"),
                reduceOnly=True,
                timeInForce=\"GTC\",
                workingType=\"CONTRACT_PRICE\",
            )
            trigger = float(trig_d)
            limit_px = float(lim_d)
            break
        except Exception as e:
            if attempt < 4 and \"-4014\" in str(e) and lim_d > tick_d:
                lim_d = (lim_d - tick_d) if side == \"BUY\" else (lim_d + tick_d)
                logger.info(f\"\U0001f4cf tick retry {symbol} | trigger={trig_s} limit={format(lim_d, 'f')}\")
                continue
            logger.warning(f\"\u26a0\ufe0f profit stop not placed {symbol} | old stop left live | {e}\")
            return None
"""


def fail(msg):
    shutil.copy2(BACKUP, TARGET)
    print(msg)
    print(f"restored from {BACKUP} \u2014 bot file was not changed")


def main():
    if not os.path.exists(TARGET):
        print(f"STOPPED missing {TARGET}")
        return
    shutil.copy2(TARGET, BACKUP)
    text = open(TARGET, encoding="utf-8").read().replace("\r\n", "\n").replace("\r", "\n")
    if MARK in text:
        fail("STOPPED tick text is already in this file")
        return
    if text.count(OLD) != 1:
        fail(f"STOPPED block count={text.count(OLD)}")
        return
    text = text.replace(OLD, NEW, 1)
    open(TARGET, "w", encoding="utf-8").write(text)
    try:
        py_compile.compile(TARGET, doraise=True)
    except Exception as e:
        fail(f"STOPPED compile: {e}")
        return
    print("DONE pieces=1")
    print(f"backup={BACKUP}")


if __name__ == "__main__":
    main()
