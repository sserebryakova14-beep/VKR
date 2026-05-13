import pandas as pd

def detect_patterns(df):
    """
    Обнаруживает свечные паттерны без фильтрации.
    Используется только для визуализации на графике.
    """
    df = df.copy()
    df['pattern'] = None
    body = abs(df['Close'] - df['Open'])
    upper_shadow = df['High'] - df[['Close','Open']].max(axis=1)
    lower_shadow = df[['Close','Open']].min(axis=1) - df['Low']
    
    df.loc[(lower_shadow > 2 * body) & (upper_shadow < body) & (body > 0), 'pattern'] = 'Hammer'
    df.loc[(upper_shadow > 2 * body) & (lower_shadow < body) & (body > 0), 'pattern'] = 'Shooting Star'
    
    for i in range(1, len(df)):
        if (df['Close'].iloc[i] > df['Open'].iloc[i] and df['Close'].iloc[i-1] < df['Open'].iloc[i-1] and
            df['Open'].iloc[i] < df['Close'].iloc[i-1] and df['Close'].iloc[i] > df['Open'].iloc[i-1]):
            df.iloc[i, df.columns.get_loc('pattern')] = 'Bullish Engulfing'
        if (df['Close'].iloc[i] < df['Open'].iloc[i] and df['Close'].iloc[i-1] > df['Open'].iloc[i-1] and
            df['Open'].iloc[i] > df['Close'].iloc[i-1] and df['Close'].iloc[i] < df['Open'].iloc[i-1]):
            df.iloc[i, df.columns.get_loc('pattern')] = 'Bearish Engulfing'
    
    for i in range(2, len(df)):
        p1, p2, cur = df.iloc[i-2], df.iloc[i-1], df.iloc[i]
        if (p1['Close'] < p1['Open'] and abs(p2['Close']-p2['Open']) < 0.3*(p2['High']-p2['Low']) and
            cur['Close'] > cur['Open'] and cur['Close'] > (p1['Open']+p1['Close'])/2):
            df.iloc[i, df.columns.get_loc('pattern')] = 'Morning Star'
        if (p1['Close'] > p1['Open'] and abs(p2['Close']-p2['Open']) < 0.3*(p2['High']-p2['Low']) and
            cur['Close'] < cur['Open'] and cur['Close'] < (p1['Open']+p1['Close'])/2):
            df.iloc[i, df.columns.get_loc('pattern')] = 'Evening Star'
    
    return df