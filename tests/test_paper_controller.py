from decimal import Decimal

from mm.config import load_config
from mm.paper_controller import PaperController
from mm.types import Side


FILTERS = {
    "tick_size": Decimal("0.01"),
    "step_size": Decimal("0.00001"),
    "min_qty": Decimal("0.00001"),
    "min_notional": Decimal("5"),
}


def book(bid: str, ask: str) -> dict[str, str]:
    return {
        "bidPrice": bid,
        "askPrice": ask,
        "bidQty": "1.0",
        "askQty": "1.0",
    }


def make_controller() -> PaperController:
    return PaperController(load_config(), FILTERS)


def test_initial_paper_quotes_are_passive_and_spot_sell_is_suppressed() -> None:
    controller = make_controller()

    result = controller.step(book("45000.00", "45000.01"))

    assert result["mode"] == "PAPER_ONLY_READ_ONLY"
    assert result["exchange_order_submission"] == "DISABLED"
    assert len(result["quotes"]) == 1
    assert result["quotes"][0]["side"] == "BUY"
    assert Decimal(result["quotes"][0]["price"]) < Decimal("45000.01")
    assert controller.resting_bid is not None
    assert controller.resting_ask is None


def test_touch_through_creates_accounted_buy_fill_and_inventory() -> None:
    controller = make_controller()
    first = controller.step(book("45000.00", "45000.01"))
    bid_price = Decimal(first["quotes"][0]["price"])

    second = controller.step(
        book(str(bid_price - Decimal("0.02")), str(bid_price - Decimal("0.01")))
    )

    assert len(second["fills"]) == 1
    assert second["fills"][0]["side"] == "BUY"
    assert second["fills"][0]["status"] == "PAPER_FILLED"
    assert controller.account.position == 8
    assert controller.account.reconciles()
    assert controller.resting_ask is not None
    assert controller.resting_ask.side is Side.SELL


def test_spot_sell_quote_never_exceeds_owned_inventory() -> None:
    controller = make_controller()
    controller.step(book("45000.00", "45000.01"))
    bid_price = controller.resting_bid
    assert bid_price is not None
    controller.step(
        book(
            str(Decimal(bid_price.price_ticks) * Decimal("0.01") - Decimal("0.02")),
            str(Decimal(bid_price.price_ticks) * Decimal("0.01") - Decimal("0.01")),
        )
    )

    assert controller.account.position == 8
    assert controller.resting_ask is not None
    assert controller.resting_ask.size_lots <= controller.account.position
    assert controller.resting_ask.quantity_btc <= Decimal("0.001")


def test_refresh_cancels_unfilled_virtual_orders() -> None:
    controller = make_controller()
    controller.step(book("45000.00", "45000.01"))
    second = controller.step(book("45000.00", "45000.01"))

    assert second["cancellations"]
    assert second["cancellations"][0]["status"] == "PAPER_CANCELLED_REPLACED"


def test_invalid_crossed_book_is_rejected() -> None:
    controller = make_controller()

    try:
        controller.step(book("45000.02", "45000.01"))
    except ValueError as exc:
        assert "crossed" in str(exc)
    else:
        raise AssertionError("crossed book should be rejected")


def test_read_only_testnet_client_exposes_no_order_methods() -> None:
    from mm.testnet_market_data import ReadOnlyTestnetMarketData

    client = ReadOnlyTestnetMarketData()

    assert hasattr(client, "market_ticker")
    assert hasattr(client, "exchange_filters")
    assert not hasattr(client, "place_limit_order")
    assert not hasattr(client, "cancel_order")
