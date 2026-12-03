"""
Bot MMD - A Simple Paper Trading Bot
====================================
A Python-based trading bot that:
- Fetches historical OHLC data from CoinGecko
- Fetches live prices from Bitpin
- Calculates RSI, EMA, and MACD indicators
- Generates BUY/SELL/HOLD signals based on a scoring system
- Simulates trades (paper trading) — no real money is used
- Logs all activity to console and a log file

Author: Amir
"""

import json
import time
import logging
import requests
import pandas as pd
from datetime import datetime
from pathlib import Path

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────
CONFIG_FILE = Path(__file__).parent / "config.json"
LOG_FILE = Path(__file__).parent / "bot.log"


def load_config():
    """Load settings from config.json"""
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("bot_mmd")


# ─────────────────────────────────────────────
# DATA FETCHING
# ─────────────────────────────────────────────
COINGECKO_MAP = {
    "XRP_USDT": "ripple",
    "BTC_USDT": "bitcoin",
    "ETH_USDT": "ethereum",
    "SOL_USDT": "solana",
}

BITPIN_URL = "https://api.bitpin.org/api/v1/mkt/tickers/"


def fetch_ohlc(symbol, days=14):
    """Fetch OHLC candles from CoinGecko (4-hour candles)."""
    coin_id = COINGECKO_MAP.get(symbol)
    if not coin_id:
        log.error(f"Symbol {symbol} not supported in COINGECKO_MAP")
        return None

    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/ohlc"
    params = {"vs_currency": "usd", "days": str(days)}

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        df = pd.DataFrame(data, columns=["time", "open", "high", "low", "close"])
        df["time"] = pd.to_datetime(df["time"], unit="ms")
        df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].astype(float)
        df = df.set_index("time").sort_index()

        # Drop the last (incomplete) candle
        df = df.iloc[:-1]
        return df
    except Exception as e:
        log.error(f"Failed to fetch OHLC for {symbol}: {e}")
        return None


def fetch_live_price(symbol):
    """Fetch the live price from Bitpin."""
    try:
        response = requests.get(BITPIN_URL, timeout=10)
        response.raise_for_status()
        for ticker in response.json():
            if ticker["symbol"] == symbol:
                return float(ticker["price"])
    except Exception as e:
        log.error(f"Failed to fetch live price for {symbol}: {e}")
    return None


# ─────────────────────────────────────────────
# INDICATORS
# ─────────────────────────────────────────────
def calculate_indicators(df, config):
    """Calculate RSI, EMA, and MACD."""
    df = df.copy()

    # RSI
    period = config["rsi"]["period"]
    delta = df["close"].diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = gains.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-10)
    df["RSI"] = 100 - (100 / (1 + rs))

    # EMA
    df["ema_fast"] = df["close"].ewm(span=config["ema"]["fast_period"], adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=config["ema"]["slow_period"], adjust=False).mean()

    # MACD
    ema_f = df["close"].ewm(span=config["macd"]["fast_period"], adjust=False).mean()
    ema_s = df["close"].ewm(span=config["macd"]["slow_period"], adjust=False).mean()
    df["macd"] = ema_f - ema_s
    df["macd_signal"] = df["macd"].ewm(span=config["macd"]["signal_period"], adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]

    return df


# ─────────────────────────────────────────────
# STRATEGY
# ─────────────────────────────────────────────
def analyze(df, config):
    """Generate a signal: BUY, SELL, or None."""
    last = df.iloc[-1]

    if pd.isna(last["RSI"]) or pd.isna(last["macd_hist"]):
        return None, {}

    scores = {
        "EMA": 1 if last["ema_fast"] > last["ema_slow"] else -1,
        "RSI": 1 if last["RSI"] < config["rsi"]["buy_threshold"]
        else (-1 if last["RSI"] > config["rsi"]["sell_threshold"] else 0),
        "MACD": 1 if last["macd_hist"] > 0 else -1,
    }

    total = sum(scores.values())
    if total >= config["signal"]["min_bullish_score"]:
        signal = "BUY"
    elif total <= -config["signal"]["min_bearish_score"]:
        signal = "SELL"
    else:
        signal = None

    snapshot = {
        "close": round(float(last["close"]), 5),
        "RSI": round(float(last["RSI"]), 2),
        "ema_fast": round(float(last["ema_fast"]), 5),
        "ema_slow": round(float(last["ema_slow"]), 5),
        "macd_hist": round(float(last["macd_hist"]), 6),
    }
    return signal, snapshot


# ─────────────────────────────────────────────
# PAPER TRADING
# ─────────────────────────────────────────────
class PaperPortfolio:
    """Simulates a trading portfolio (no real money)."""

    def __init__(self, initial_usdt):
        self.usdt = initial_usdt
        self.coin = 0.0
        self.trades = []

    def buy(self, price, amount_usdt):
        if self.usdt < amount_usdt:
            log.warning(f"Insufficient USDT: have {self.usdt:.2f}, need {amount_usdt:.2f}")
            return False
        qty = amount_usdt / price
        self.usdt -= amount_usdt
        self.coin += qty
        self.trades.append({"side": "BUY", "price": price, "qty": qty})
        log.info(f"🟢 BUY  | price={price:.5f} | qty={qty:.4f} | USDT left={self.usdt:.2f}")
        return True

    def sell(self, price):
        if self.coin <= 0:
            log.warning("No coin to sell.")
            return False
        qty = self.coin
        proceeds = qty * price
        self.usdt += proceeds
        self.coin = 0.0
        self.trades.append({"side": "SELL", "price": price, "qty": qty})
        log.info(f"🔴 SELL | price={price:.5f} | qty={qty:.4f} | USDT={self.usdt:.2f}")
        return True

    def summary(self, current_price):
        total_value = self.usdt + (self.coin * current_price)
        return {
            "usdt": round(self.usdt, 2),
            "coin": round(self.coin, 6),
            "total_value": round(total_value, 2),
            "trades": len(self.trades),
        }


# ─────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────
def main():
    config = load_config()
    symbol = config["symbol"]
    interval = config.get("check_interval_seconds", 300)

    portfolio = PaperPortfolio(config["initial_balance_usdt"])
    last_signal = None

    log.info("═" * 55)
    log.info(f"🤖 Bot MMD started | symbol={symbol} | balance={portfolio.usdt} USDT")
    log.info("═" * 55)

    while True:
        try:
            log.info(f"── Checking {symbol} ──")

            # 1. Fetch data
            df = fetch_ohlc(symbol, days=config.get("data_days", 14))
            if df is None or len(df) < 30:
                log.warning("Not enough data, skipping this cycle.")
                time.sleep(interval)
                continue

            # 2. Calculate indicators
            df = calculate_indicators(df, config)

            # 3. Analyze
            signal, snapshot = analyze(df, config)

            if not snapshot:
                log.warning("Could not analyze data.")
                time.sleep(interval)
                continue

            # 4. Get live price for paper trading
            live_price = fetch_live_price(symbol)
            if live_price is None:
                log.warning("Live price unavailable, using last candle close.")
                live_price = snapshot["close"]

            log.info(
                f"Price={snapshot['close']} | RSI={snapshot['RSI']} | "
                f"EMA9={snapshot['ema_fast']} | EMA21={snapshot['ema_slow']} | "
                f"MACD_hist={snapshot['macd_hist']}"
            )

            # 5. Execute paper trades
            if signal == "BUY" and last_signal != "BUY":
                portfolio.buy(live_price, config["trade_amount_usdt"])
            elif signal == "SELL" and last_signal != "SELL":
                portfolio.sell(live_price)
            else:
                log.info(f"Signal: {signal or 'NONE'} — no action taken.")

            last_signal = signal

            # 6. Print portfolio summary
            summary = portfolio.summary(live_price)
            log.info(
                f"Portfolio → USDT={summary['usdt']} | Coin={summary['coin']} | "
                f"Total={summary['total_value']} | Trades={summary['trades']}"
            )

        except Exception as e:
            log.exception(f"Unexpected error in main loop: {e}")

        log.info(f"Sleeping {interval}s...\n")
        time.sleep(interval)


if __name__ == "__main__":
    main()