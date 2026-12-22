import logging
from datetime import datetime

import MetaTrader5 as mt5
import pandas as pd

from config import Config
from core.enums import Direction

logger = logging.getLogger(__name__)


class MT5Client:

    def __init__(self, config: Config):
        self.config = config
        self._connected = False

    def connect(self) -> bool:
        acc = self.config.mt5_account

        init_kwargs = {}
        if acc.path:
            init_kwargs["path"] = acc.path

        if acc.login and acc.password and acc.server:
            init_kwargs["login"] = acc.login
            init_kwargs["password"] = acc.password
            init_kwargs["server"] = acc.server

        if not mt5.initialize(**init_kwargs):
            logger.error("MT5 initialize failed: %s", mt5.last_error())
            return False

        if acc.login and acc.password and acc.server and not init_kwargs.get("login"):
            if not mt5.login(acc.login, password=acc.password, server=acc.server):
                logger.error("MT5 login failed: %s", mt5.last_error())
                mt5.shutdown()
                return False

        self._connected = True
        info = mt5.account_info()
        if info is not None:
            logger.info(
                "Connected to MT5 — account=%s, server=%s, balance=%.2f",
                info.login, info.server, info.balance,
            )
        return True

    def shutdown(self):
        if self._connected:
            mt5.shutdown()
            self._connected = False

    def get_bars(self, symbol: str, timeframe: int, count: int = 500) -> pd.DataFrame:
        if not mt5.symbol_select(symbol, True):
            logger.warning("Symbol %s not available", symbol)
            return pd.DataFrame()

        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        if rates is None or len(rates) == 0:
            logger.warning("No rates for %s TF=%s", symbol, timeframe)
            return pd.DataFrame()

        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        df.rename(columns={
            "time": "time",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "tick_volume": "volume",
        }, inplace=True)
        return df

    def _validate_stops(
        self,
        symbol: str,
        direction: Direction,
        price: float,
        stop_loss: float,
        take_profit: float,
    ) -> tuple[float, float]:
        sym_info = mt5.symbol_info(symbol)
        if sym_info is None:
            return stop_loss, take_profit

        digits = sym_info.digits
        point = sym_info.point
        min_distance = sym_info.trade_stops_level * point

        if min_distance <= 0:
            spread = abs(sym_info.ask - sym_info.bid)
            min_distance = spread * 3

        if direction == Direction.BUY:
            if abs(price - stop_loss) < min_distance:
                stop_loss = price - min_distance
            if abs(take_profit - price) < min_distance:
                take_profit = price + min_distance
        else:
            if abs(stop_loss - price) < min_distance:
                stop_loss = price + min_distance
            if abs(price - take_profit) < min_distance:
                take_profit = price - min_distance

        return round(stop_loss, digits), round(take_profit, digits)

    def open_order(
        self,
        symbol: str,
        direction: Direction,
        entry_price: float,
        stop_loss: float,
        take_profit: float,
    ) -> int | None:
        cfg = self.config.trading

        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error("[%s] No tick data", symbol)
            return None

        if direction == Direction.BUY:
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        elif direction == Direction.SELL:
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            return None

        orig_sl, orig_tp = stop_loss, take_profit
        stop_loss, take_profit = self._validate_stops(
            symbol, direction, price, stop_loss, take_profit,
        )

        sym_info = mt5.symbol_info(symbol)
        digits = sym_info.digits if sym_info else 5
        price = round(price, digits)

        if orig_sl != stop_loss or orig_tp != take_profit:
            logger.warning(
                "[%s] Stops adjusted — SL: %.*f -> %.*f, TP: %.*f -> %.*f (min distance enforced)",
                symbol, digits, orig_sl, digits, stop_loss, digits, orig_tp, digits, take_profit,
            )

        logger.info(
            "[%s] Sending %s order — price=%.*f, SL=%.*f, TP=%.*f, lot=%.2f, magic=%d",
            symbol, direction.name, digits, price, digits, stop_loss, digits, take_profit,
            cfg.lot_size_for(symbol), cfg.magic_number,
        )

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": cfg.lot_size_for(symbol),
            "type": order_type,
            "price": price,
            "sl": stop_loss,
            "tp": take_profit,
            "deviation": cfg.slippage,
            "magic": cfg.magic_number,
            "comment": "ICT Hybrid PRO v3",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None:
            logger.error("[%s] order_send returned None — last_error=%s", symbol, mt5.last_error())
            return None

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(
                "[%s] Order REJECTED — retcode=%s, comment=%s, request_id=%s",
                symbol, result.retcode, result.comment, result.request_id,
            )
            logger.error(
                "[%s] Reject details — price=%.*f, SL=%.*f, TP=%.*f, volume=%.2f, bid=%.*f, ask=%.*f",
                symbol, digits, price, digits, stop_loss, digits, take_profit,
                cfg.lot_size_for(symbol), digits, result.bid, digits, result.ask,
            )
            return None

        logger.info(
            "[%s] Order FILLED — ticket=%s, %s %.2f lots @ %.*f, SL=%.*f, TP=%.*f, deal=%s",
            symbol, result.order, direction.name, cfg.lot_size_for(symbol),
            digits, result.price, digits, stop_loss, digits, take_profit, result.deal,
        )
        return result.order

    def close_position(self, ticket: int) -> bool:
        position = mt5.positions_get(ticket=ticket)
        if position is None or len(position) == 0:
            logger.warning("Close — ticket %s not found (already closed?)", ticket)
            return False

        pos = position[0]
        symbol = pos.symbol
        profit = pos.profit

        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error("[%s] Close — no tick data for ticket %s", symbol, ticket)
            return False

        if pos.type == mt5.ORDER_TYPE_BUY:
            order_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            order_type = mt5.ORDER_TYPE_BUY
            price = tick.ask

        logger.info(
            "[%s] Closing ticket %s — type=%s, volume=%.2f, open_price=%.5f, current_profit=%.2f",
            symbol, ticket, "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL",
            pos.volume, pos.price_open, profit,
        )

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "deviation": self.config.trading.slippage,
            "magic": self.config.trading.magic_number,
            "comment": "ICT close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None:
            logger.error("[%s] Close order_send returned None — last_error=%s", symbol, mt5.last_error())
            return False

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(
                "[%s] Close REJECTED — ticket=%s, retcode=%s, comment=%s",
                symbol, ticket, result.retcode, result.comment,
            )
            return False

        logger.info(
            "[%s] Position CLOSED — ticket=%s, profit=%.2f, close_price=%.5f",
            symbol, ticket, profit, price,
        )
        return True

    def has_open_position(self, symbol: str) -> bool:
        positions = mt5.positions_get(
            symbol=symbol,
        )
        if positions is None:
            return False
        for pos in positions:
            if pos.magic == self.config.trading.magic_number:
                return True
        return False
