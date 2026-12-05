
from decimal import Decimal

from mm.testnet_config import TestnetSettings
from mm.binance_testnet import BinanceTestnetClient
from mm.risk.testnet_gate import (
    TestnetRiskManager,
    TestnetRiskError,
)


def main():
    settings = TestnetSettings.from_environment()
    client = BinanceTestnetClient(settings)
    risk = TestnetRiskManager(settings)

    filters = client.exchange_filters()

    try:
        risk.validate_order(
            side="BUY",
            price=Decimal("44429.45"),
            quantity=Decimal("0.0005"),
            current_position_btc=Decimal("0"),
            open_orders=0,
            daily_pnl_usdt=Decimal("0"),
            filters=filters,
        )

        print("FAIL: Risk gate allowed the order.")

    except TestnetRiskError as error:
        print("Risk gate blocked the order:", error)
        print("Risk gate safety test passed.")

    print("No order was submitted.")


if __name__ == "__main__":
    main()
