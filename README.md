# 🤖 Bot MMD - Paper Trading Bot

A simple, educational Python-based trading bot that simulates cryptocurrency trading. 
It fetches data from CoinGecko and Bitpin, calculates technical indicators, 
and executes **paper trades** (no real money is used).

## ✨ Features

- 📊 **Multi-Indicator Strategy**: Combines RSI, EMA, and MACD for signal generation.
- 🌐 **Dual Data Sources**: Historical OHLC from CoinGecko, live prices from Bitpin.
- 💼 **Paper Trading Portfolio**: Simulates buys and sells with a virtual balance.
- 📝 **Structured Logging**: All activity is logged to console and `bot.log`.
- ⚙️ **Configurable**: All parameters (symbol, intervals, thresholds) are in `config.json`.

## 🛠️ Tech Stack

- **Python 3.10+**
- **requests** — HTTP requests to APIs
- **pandas** — Data manipulation and indicator calculation
- **SQLite** (built-in) — Not used yet, but planned for trade history.

## 🚀 How to Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-username/bot_mmd.git
   cd bot_mmd
