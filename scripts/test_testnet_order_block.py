
from decimal import Decimal

from mm.testnet_config import TestnetSettings
from mm.binance_testnet import (
    BinanceTestnetClient,
    BinanceTestnetError,
)


def main():
    settings = TestnetSettings.from_environment()
    client = BinanceTestnetClient(settings)

    print("Trading enabled:", settings.trading_enabled)
    print("Emergency stop:", settings.emergency_stop)
    print("Can submit orders:", settings.can_submit_orders)

    try:
        client.place_limit_order(
            side="BUY",
            price=Decimal("49000"),
            quantity=Decimal("0.0005"),
            client_order_id="YUBI-DRYRUN-001",
        )

        print("FAIL: The safety lock did not block the order.")

    except BinanceTestnetError as error:
        print("Safety test passed:", error)


if __name__ == "__main__":
    main()
