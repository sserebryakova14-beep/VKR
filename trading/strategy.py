import pandas as pd

def generate_signals_two_stage(df, rsi_oversold=30, rsi_overbought=70, sma_period=200):
    """
    Двухэтапная фильтрация:
    - Первый этап (визуальный) – распознавание свечных паттернов (отдельно на графике)
    - Второй этап – подтверждение индикаторами RSI и SMA.
    Результирующий сигнал BUY: цена выше SMA И RSI пересекает 30 снизу вверх.
    Сигнал SELL (закрытие): RSI > 70.
    """
    df = df.copy()
    df['signal'] = None
    if 'RSI' not in df.columns or 'SMA' not in df.columns:
        return df
    
    for i in range(1, len(df)):
        rsi_prev = df['RSI'].iloc[i-1]
        rsi_curr = df['RSI'].iloc[i]
        price = df['Close'].iloc[i]
        above_trend = price > df['SMA'].iloc[i] if not pd.isna(df['SMA'].iloc[i]) else False
        
        if above_trend and (rsi_prev < rsi_oversold and rsi_curr >= rsi_oversold):
            df.iloc[i, df.columns.get_loc('signal')] = 'buy'
        elif rsi_curr > rsi_overbought:
            df.iloc[i, df.columns.get_loc('signal')] = 'sell'
    return df