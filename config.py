import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class SessionsConfig:
    timezone: str = "Etc/UTC"
    asia_start: str = "00:00"
    asia_end: str = "06:00"
    london_start: str = "07:00"
    london_end: str = "11:00"
    ny_start: str = "13:00"
    ny_end: str = "16:00"


@dataclass
class ICTConfig:
    ema_fast: int = 20
    ema_slow: int = 50
    min_score: int = 5
    structure_length: int = 10
    displacement_atr: float = 0.8
    range_length: int = 20


@dataclass
class FractalConfig:
    enabled: bool = True
    show_labels: bool = True


@dataclass
class RiskConfig:
    risk_cash: float = 250.0
    atr_length: int = 14
    stop_atr: float = 1.5


@dataclass
class MT5AccountConfig:
    login: int = 0
    password: str = ""
    server: str = ""
    path: str = ""

    @classmethod
    def from_env(cls) -> "MT5AccountConfig":
        return cls(
            login=int(os.getenv("MT5_LOGIN", "0")),
            password=os.getenv("MT5_PASSWORD", ""),
            server=os.getenv("MT5_SERVER", ""),
            path=os.getenv("MT5_PATH", ""),
        )


@dataclass
class TradingConfig:
    symbols: list[str] = None
    lot_sizes: dict[str, float] = None
    magic_number: int = 202401
    default_lot_size: float = 0.1
    slippage: int = 20
    loop_interval_seconds: int = 10

    def __post_init__(self):
        if self.symbols is None:
            self.symbols = []
        if self.lot_sizes is None:
            self.lot_sizes = {}

    def lot_size_for(self, symbol: str) -> float:
        return self.lot_sizes.get(symbol, self.default_lot_size)


@dataclass
class Config:
    mt5_account: MT5AccountConfig = None
    sessions: SessionsConfig = None
    ict: ICTConfig = None
    fractal: FractalConfig = None
    risk: RiskConfig = None
    trading: TradingConfig = None

    def __post_init__(self):
        if self.mt5_account is None:
            self.mt5_account = MT5AccountConfig.from_env()
        if self.sessions is None:
            self.sessions = SessionsConfig()
        if self.ict is None:
            self.ict = ICTConfig()
        if self.fractal is None:
            self.fractal = FractalConfig()
        if self.risk is None:
            self.risk = RiskConfig()
        if self.trading is None:
            self.trading = TradingConfig()
        if not self.trading.symbols:
            raw = os.getenv("TRADING_SYMBOLS", "EURUSD")
            self.trading.symbols = [s.strip() for s in raw.split(",") if s.strip()]
        if not self.trading.lot_sizes:
            for sym in self.trading.symbols:
                env_key = f"LOT_SIZE_{sym.upper()}"
                val = os.getenv(env_key)
                if val:
                    self.trading.lot_sizes[sym] = float(val)
