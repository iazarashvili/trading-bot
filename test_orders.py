"""Test script: opens one BUY order per symbol with SL/TP, then asks to close them."""

import MetaTrader5 as mt5
from config import Config


def main():
    config = Config()
    acc = config.mt5_account

    if not mt5.initialize(path=acc.path, login=acc.login, password=acc.password, server=acc.server):
        print(f"MT5 init failed: {mt5.last_error()}")
        return

    info = mt5.account_info()
    print(f"Connected — account={info.login}, balance={info.balance}")

    symbols = config.trading.symbols
    tickets = []

    for symbol in symbols:
        if not mt5.symbol_select(symbol, True):
            print(f"[{symbol}] Symbol not available, skipping")
            continue

        tick = mt5.symbol_info_tick(symbol)
        sym_info = mt5.symbol_info(symbol)
        if tick is None or sym_info is None:
            print(f"[{symbol}] No tick data, skipping")
            continue

        ask = tick.ask
        bid = tick.bid
        spread = ask - bid
        digits = sym_info.digits

        # SL/TP = 10x spread distance — safe for any instrument
        distance = max(spread * 10, sym_info.trade_stops_level * sym_info.point)
        sl = round(ask - distance, digits)
        tp = round(ask + distance, digits)

        print(f"\n[{symbol}] ask={ask}, bid={bid}, spread={spread:.{digits}f}")
        print(f"[{symbol}] Opening BUY — SL={sl:.{digits}f}, TP={tp:.{digits}f}, distance={distance:.{digits}f}")

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": sym_info.volume_min,
            "type": mt5.ORDER_TYPE_BUY,
            "price": ask,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 999999,
            "comment": "ICT TEST ORDER",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None:
            print(f"[{symbol}] order_send returned None: {mt5.last_error()}")
            continue

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"[{symbol}] FAILED — retcode={result.retcode}, comment={result.comment}")
        else:
            print(f"[{symbol}] SUCCESS — ticket={result.order}")
            tickets.append(result.order)

    if not tickets:
        print("\nNo orders opened.")
        mt5.shutdown()
        return

    print(f"\n{'='*50}")
    print(f"Opened {len(tickets)} test orders: {tickets}")
    print(f"Check MT5 terminal to verify SL/TP are correct.")
    print(f"{'='*50}")

    answer = input("\nClose all test orders? (y/n): ").strip().lower()
    if answer == "y":
        for ticket in tickets:
            positions = mt5.positions_get(ticket=ticket)
            if positions is None or len(positions) == 0:
                print(f"Ticket {ticket} already closed")
                continue

            pos = positions[0]
            close_price = mt5.symbol_info_tick(pos.symbol).bid

            close_request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": pos.symbol,
                "volume": pos.volume,
                "type": mt5.ORDER_TYPE_SELL,
                "position": ticket,
                "price": close_price,
                "deviation": 20,
                "magic": 999999,
                "comment": "ICT TEST CLOSE",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }

            res = mt5.order_send(close_request)
            if res and res.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"[{pos.symbol}] Closed ticket {ticket}")
            else:
                print(f"[{pos.symbol}] Close failed: {res}")
    else:
        print("Orders left open. Close them manually from MT5.")

    mt5.shutdown()


if __name__ == "__main__":
    main()
