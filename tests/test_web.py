import pytest

from mm.simulation import StepRecord
from mm.web import (
    MarketDataError,
    _serialize_klines,
    _serialize_market_ticker,
    _serialize_step,
)


def test_web_serializes_actual_quote_without_hidden_true_value() -> None:
    record = StepRecord(
        step=7,
        true_value=10002.0,
        position=12,
        cash=450,
        bid_price=9995,
        bid_size=8,
        ask_price=10005,
        ask_size=8,
        fair_value=10000.0,
    )

    payload = _serialize_step(record, tick_size=0.01)

    assert payload == {
        "step": 7,
        "bid_price": 99.95,
        "bid_size": 8,
        "ask_price": 100.05,
        "ask_size": 8,
        "fair_value": 100.0,
        "position": 12,
    }
    assert "true_value" not in payload


def test_market_ticker_calculates_spread_and_mid_from_exchange_prices() -> None:
    payload = _serialize_market_ticker(
        {
            "symbol": "BTCUSDT",
            "bidPrice": "100.01000000",
            "bidQty": "0.5",
            "askPrice": "100.03000000",
            "askQty": "1.25",
        }
    )

    assert payload["spread"] == "0.02000000"
    assert payload["mid_price"] == "100.02000000"
    assert payload["bid_size"] == "0.5"
    assert payload["ask_size"] == "1.25"


def test_market_ticker_rejects_crossed_exchange_book() -> None:
    with pytest.raises(MarketDataError, match="crossed or locked"):
        _serialize_market_ticker(
            {
                "symbol": "BTCUSDT",
                "bidPrice": "100.03",
                "bidQty": "0.5",
                "askPrice": "100.03",
                "askQty": "1.25",
            }
        )


def test_kline_serializer_preserves_actual_ohlcv_values() -> None:
    payload = _serialize_klines(
        [
            [
                1_700_000_000_000,
                "100.00",
                "105.00",
                "98.00",
                "102.50",
                "3.75",
                1_700_000_059_999,
                "380.00",
            ]
        ],
        "1m",
    )

    assert payload["symbol"] == "BTCUSDT"
    assert payload["interval"] == "1m"
    assert payload["candles"] == [
        {
            "open_time": 1_700_000_000_000,
            "close_time": 1_700_000_059_999,
            "open": "100.00",
            "high": "105.00",
            "low": "98.00",
            "close": "102.50",
            "volume": "3.75",
            "closed": True,
        }
    ]


def test_kline_serializer_rejects_invalid_interval_and_ohlc() -> None:
    with pytest.raises(ValueError, match="unsupported interval"):
        _serialize_klines([], "10m")

    with pytest.raises(MarketDataError, match="inconsistent candle prices"):
        _serialize_klines(
            [
                [
                    1_700_000_000_000,
                    "100",
                    "99",
                    "98",
                    "102",
                    "1",
                    1_700_000_059_999,
                    "100",
                ]
            ],
            "1m",
        )
