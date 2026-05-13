import yfinance as yf
import pandas as pd

def load_forex_data(symbol='EURUSD=X', interval='1h', period='3mo', start=None, end=None):
    """
    Загружает данные через yfinance.
    interval: '1m','5m','15m','30m','1h','4h','1d'
    period: '1d','5d','1mo','3mo','6mo','1y','2y','5y','10y','ytd','max'
    """
    ticker = yf.Ticker(symbol)
    df = ticker.history(interval=interval, period=period, start=start, end=end)
    if df.empty:
        raise ValueError(f"Нет данных для {symbol} с интервалом {interval}")
    df = df.rename_axis('Date')
    return df