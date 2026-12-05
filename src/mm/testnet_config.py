
"""Safety-first configuration for Binance Spot Testnet."""

from dataclasses import dataclass
import os


# Fixed endpoint: this adapter must never connect to production Binance.
BINANCE_TESTNET_BASE_URL = "https://testnet.binance.vision"
TRADING_SYMBOL = "BTCUSDT"


def _read_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip().lower()

    if normalized in {"true", "1", "yes", "on"}:
        return True

    if normalized in {"false", "0", "no", "off"}:
        return False

    raise ValueError(f"{name} must be true or false")


@dataclass(frozen=True)
class TestnetSettings:
    api_key: str
    api_secret: str

    trading_enabled: bool = False
    emergency_stop: bool = True

    max_order_notional_usdt: float = 25.0
    max_position_btc: float = 0.001
    max_open_orders: int = 2
    max_daily_loss_usdt: float = 5.0

    @classmethod
    def from_environment(cls) -> "TestnetSettings":
        settings = cls(
            api_key=os.getenv("BINANCE_API_KEY", "").strip(),
            api_secret=os.getenv("BINANCE_API_SECRET", "").strip(),
            trading_enabled=_read_bool("TRADING_ENABLED", False),
            emergency_stop=_read_bool("EMERGENCY_STOP", True),
            max_order_notional_usdt=float(
                os.getenv("MAX_ORDER_NOTIONAL_USDT", "25")
            ),
            max_position_btc=float(
                os.getenv("MAX_POSITION_BTC", "0.001")
            ),
            max_open_orders=int(
                os.getenv("MAX_OPEN_ORDERS", "2")
            ),
            max_daily_loss_usdt=float(
                os.getenv("MAX_DAILY_LOSS_USDT", "5")
            ),
        )

        settings.validate()
        return settings

    def validate(self) -> None:
        if self.max_order_notional_usdt <= 0:
            raise ValueError("Maximum order notional must be positive")

        if self.max_position_btc <= 0:
            raise ValueError("Maximum BTC position must be positive")

        if self.max_open_orders < 1:
            raise ValueError("Maximum open orders must be at least 1")

        if self.max_daily_loss_usdt <= 0:
            raise ValueError("Maximum daily loss must be positive")

    @property
    def can_submit_orders(self) -> bool:
        return (
            self.trading_enabled
            and not self.emergency_stop
            and bool(self.api_key)
            and bool(self.api_secret)
        )

    def require_credentials(self) -> None:
        if not self.api_key or not self.api_secret:
            raise RuntimeError(
                "Binance Testnet API credentials are missing"
            )
