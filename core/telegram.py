import logging
import os
from urllib.request import urlopen, Request
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class TelegramNotifier:

    def __init__(self):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.enabled = bool(self.token and self.chat_id)

        if not self.enabled:
            logger.warning("Telegram notifications disabled — missing token or chat_id")

    def send(self, text: str):
        if not self.enabled:
            return

        url = (
            f"https://api.telegram.org/bot{self.token}/sendMessage"
            f"?chat_id={self.chat_id}"
            f"&parse_mode=HTML"
            f"&text={quote(text)}"
        )

        try:
            req = Request(url, method="GET")
            with urlopen(req, timeout=10) as resp:
                if resp.status != 200:
                    logger.warning("Telegram send failed: status=%s", resp.status)
        except Exception as e:
            logger.warning("Telegram send error: %s", e)

    def signal(self, symbol: str, direction: str, score: int, entry: float, target: float, sl: float, session: str):
        digits = 2 if "BTC" in symbol else 3 if "XAU" in symbol else 5
        self.send(
            f"<b>NEW SIGNAL</b>\n"
            f"Symbol: <b>{symbol}</b>\n"
            f"Session: {session}\n"
            f"Direction: <b>{direction}</b>\n"
            f"Score: {score}/10\n"
            f"Entry: {entry:.{digits}f}\n"
            f"SL: {sl:.{digits}f}\n"
            f"TP: {target:.{digits}f}"
        )

    def order_opened(self, symbol: str, direction: str, ticket: int, price: float, sl: float, tp: float):
        digits = 2 if "BTC" in symbol else 3 if "XAU" in symbol else 5
        self.send(
            f"<b>ORDER OPENED</b>\n"
            f"Symbol: <b>{symbol}</b>\n"
            f"Direction: <b>{direction}</b>\n"
            f"Ticket: {ticket}\n"
            f"Price: {price:.{digits}f}\n"
            f"SL: {sl:.{digits}f}\n"
            f"TP: {tp:.{digits}f}"
        )

    def order_closed(self, symbol: str, ticket: int, reason: str):
        self.send(
            f"<b>ORDER CLOSED</b>\n"
            f"Symbol: <b>{symbol}</b>\n"
            f"Ticket: {ticket}\n"
            f"Reason: {reason}"
        )

    def forecast_result(self, symbol: str, hit: bool, pnl: float):
        emoji = "HIT" if hit else "MISS"
        self.send(
            f"<b>FORECAST {emoji}</b>\n"
            f"Symbol: <b>{symbol}</b>\n"
            f"P/L: ${pnl:.2f}"
        )
