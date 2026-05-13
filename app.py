import os
import time
import threading
import pickle
import hashlib
from datetime import datetime
from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
import pandas as pd
import matplotlib.pyplot as plt
import mplfinance as mpf

from trading.data_loader import load_forex_data
from trading.indicators import compute_rsi, compute_sma
from trading.strategy import generate_signals_two_stage   # новая функция
from trading.account import TradingAccount
from trading.patterns import detect_patterns

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key-for-testing')
csrf = CSRFProtect(app)

os.makedirs('static', exist_ok=True)
os.makedirs('logs', exist_ok=True)
os.makedirs('cache', exist_ok=True)

plt.switch_backend('Agg')

# ------------------ КЭШ ------------------
def get_cache_key(symbol, interval, period, start=None, end=None):
    data_str = f"{symbol}_{interval}_{period}_{start}_{end}"
    return hashlib.md5(data_str.encode()).hexdigest()

def load_cached_data(cache_key):
    path = os.path.join('cache', f"{cache_key}.pkl")
    if os.path.exists(path):
        with open(path, 'rb') as f:
            return pickle.load(f)
    return None

def save_cached_data(cache_key, df):
    path = os.path.join('cache', f"{cache_key}.pkl")
    with open(path, 'wb') as f:
        pickle.dump(df, f)

# ------------------ БЭКТЕСТ (двухэтапная фильтрация) ------------------
def run_backtest(df, lot_size=0.01, rsi_oversold=30, rsi_overbought=70, sma_period=200):
    
    account = TradingAccount(initial_balance=10000.0, lot_size=lot_size)
    df = df.copy()
    df['RSI'] = compute_rsi(df['Close'])
    df['SMA'] = compute_sma(df['Close'], sma_period)   # используем SMA как основной трендовый фильтр
    df = generate_signals_two_stage(df, rsi_oversold, rsi_overbought, sma_period)
    
    for i in range(max(sma_period, 14), len(df)):
        row = df.iloc[i]
        signal = row.get('signal')
        price = row['Close']
        date = row.name
        if signal == 'buy' and len(account.open_positions) == 0:
            account.open_position('buy', price, date)
        elif signal == 'sell' and len(account.open_positions) > 0:
            account.close_position(account.open_positions[0], price, date)
    if account.open_positions:
        last_price = df.iloc[-1]['Close']
        last_date = df.index[-1]
        account.close_position(account.open_positions[0], last_price, last_date)
    return account

# ------------------ ПОСТРОЕНИЕ ГРАФИКОВ ------------------
def build_signal_chart(df, save_path='static/chart_signals.png'):
    plt.figure(figsize=(12, 5))
    plt.plot(df.index, df['Close'], label='Цена', linewidth=1)
    if 'SMA' in df.columns:
        plt.plot(df.index, df['SMA'], label='SMA (трендовый фильтр)', linewidth=1.5, color='orange')
    signals = df[df['signal'].notna()]
    buy_signals = signals[signals['signal'] == 'buy']
    sell_signals = signals[signals['signal'] == 'sell']
    plt.scatter(buy_signals.index, buy_signals['Close'], marker='^', color='green', s=100, label='Покупка (сигнал)')
    plt.scatter(sell_signals.index, sell_signals['Close'], marker='v', color='red', s=100, label='Продажа (закрытие)')
    plt.title('Двухэтапная фильтрация: паттерны + RSI + SMA')
    plt.legend()
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()

def build_rsi_chart(df, save_path='static/chart_rsi.png'):
    plt.figure(figsize=(12, 3))
    plt.plot(df.index, df['RSI'], color='purple', linewidth=1.5)
    plt.axhline(30, linestyle='--', color='gray', label='Перепроданность (30)')
    plt.axhline(70, linestyle='--', color='gray', label='Перекупленность (70)')
    plt.title('RSI – индикатор подтверждения')
    plt.legend()
    plt.tight_layout()
    plt.savefig(save_path)
    plt.close()

def build_candle_pattern_chart(df, save_path='static/chart_candles.png', max_candles=60):
    if len(df) > max_candles:
        df = df.tail(max_candles)
    plot_df = df[['Open', 'High', 'Low', 'Close']]
    pattern_style = {
        'Hammer': ('green', '^'),
        'Shooting Star': ('red', 'v'),
        'Bullish Engulfing': ('lime', 's'),
        'Bearish Engulfing': ('orange', 's'),
        'Morning Star': ('cyan', 'D'),
        'Evening Star': ('magenta', 'D'),
    }
    addplots = []
    for pattern, (color, marker) in pattern_style.items():
        markers = pd.Series(index=plot_df.index, dtype=float)
        for idx in df.index:
            if df.loc[idx, 'pattern'] == pattern:
                markers[idx] = df.loc[idx, 'High'] + 0.0005
        if markers.notna().any():
            addplots.append(mpf.make_addplot(markers, type='scatter', marker=marker,
                                             markersize=40, color=color, label=pattern))
    mpf.plot(plot_df, type='candle', style='charles',
             title=f'Свечной график с паттернами (последние {len(df)} свечей)',
             ylabel='Price', addplot=addplots, figsize=(14, 7),
             savefig=save_path)

# ------------------ СПРАВКА ПО ПАТТЕРНАМ ------------------
PATTERN_HELP = {
    'Hammer': 'Бычий паттерн разворота. Возникает после нисходящего тренда. Подтверждается RSI<35.',
    'Shooting Star': 'Медвежий паттерн разворота. Возникает после восходящего тренда. Подтверждается RSI>65.',
    'Bullish Engulfing': 'Бычий паттерн. Длинная белая свеча перекрывает предыдущую чёрную. Сигнал к покупке при RSI<35.',
    'Bearish Engulfing': 'Медвежий паттерн. Длинная чёрная свеча перекрывает предыдущую белую. Сигнал к продаже при RSI>65.',
    'Morning Star': 'Трёхсвечной бычий паттерн разворота. Подтверждение RSI<35.',
    'Evening Star': 'Трёхсвечной медвежий паттерн разворота. Подтверждение RSI>65.'
}

# ------------------ LIVE-ТЕСТ ------------------
class LiveAccount:
    def __init__(self, initial_balance=10000):
        self.balance = initial_balance
        self.position = None
        self.trades = []
    def open_position(self, price, date):
        if self.position is None:
            self.position = {'entry_price': price, 'open_date': date}
    def close_position(self, price, date):
        if self.position:
            pnl = (price - self.position['entry_price']) * 10000
            self.balance += pnl
            self.trades.append({
                'open_price': self.position['entry_price'],
                'close_price': price,
                'pnl': pnl,
                'open_date': self.position['open_date'],
                'close_date': date
            })
            self.position = None
    def save_trades(self):
        if self.trades:
            pd.DataFrame(self.trades).to_csv('logs/live_trades.csv', index=False)

live_account = None
last_live_signal = None
live_running = False
live_thread = None

def live_worker(interval_minutes=30):
    global live_account, last_live_signal, live_running
    while live_running:
        try:
            # Используем 60m и период 1 месяц для надёжности
            df = load_forex_data(symbol='USDJPY=X', interval='60m', period='1mo')
            if df is None or len(df) < 50:
                print("Недостаточно данных, жду...")
                time.sleep(60)
                continue
            df['RSI'] = compute_rsi(df['Close'])
            df['SMA'] = compute_sma(df['Close'], 200)
            last_rsi = df['RSI'].iloc[-1]
            prev_rsi = df['RSI'].iloc[-2]
            price = df['Close'].iloc[-1]
            above_trend = price > df['SMA'].iloc[-1]
            buy_signal = above_trend and (prev_rsi < 30 and last_rsi >= 30)
            sell_signal = live_account and live_account.position is not None and last_rsi > 70
            
            if live_account:
                if buy_signal and live_account.position is None:
                    live_account.open_position(price, datetime.now())
                    last_live_signal = 'buy'
                    print(f"[LIVE] buy signal at {price}")
                elif sell_signal and live_account.position is not None:
                    live_account.close_position(price, datetime.now())
                    last_live_signal = 'sell'
                    print(f"[LIVE] sell signal at {price}")
                live_account.save_trades()
        except Exception as e:
            print(f"LIVE error: {e}")
            time.sleep(60)  # пауза перед повторной попыткой
        time.sleep(interval_minutes * 60)
# ------------------ МАРШРУТЫ ------------------
@app.route('/', methods=['GET', 'POST'])
@csrf.exempt
def index():
    if request.method == 'POST':
        symbol = request.form.get('symbol', 'EURUSD=X')
        interval = request.form.get('interval', '1h')
        lot_size = float(request.form.get('lot_size', 0.01))
        period = request.form.get('period', '3mo')
        start_date = request.form.get('start_date', '')
        end_date = request.form.get('end_date', '')
    else:
        symbol = 'EURUSD=X'
        interval = '1h'
        lot_size = 0.01
        period = '3mo'
        start_date = ''
        end_date = ''

    start = pd.to_datetime(start_date) if start_date else None
    end = pd.to_datetime(end_date) if end_date else None

    cache_key = get_cache_key(symbol, interval, period, start, end)
    df = load_cached_data(cache_key)
    if df is None:
        try:
            df = load_forex_data(symbol=symbol, interval=interval, period=period, start=start, end=end)
            save_cached_data(cache_key, df)
        except Exception as e:
            return f"Ошибка загрузки: {e}"

    if df.empty:
        return "Нет данных"

    # ---- Подготовка данных для двухэтапной фильтрации ----
    df_strat = df.copy()
    df_strat['RSI'] = compute_rsi(df_strat['Close'])
    df_strat['SMA'] = compute_sma(df_strat['Close'], 200)
    df_strat = generate_signals_two_stage(df_strat, sma_period=200)

    # ---- Бэктест ----
    account = run_backtest(df, lot_size=lot_size)
    account.save_trades_to_csv('logs/backtest_trades.csv')

    # ---- Визуализация паттернов (этап 1) ----
    df_pattern = df.copy()
    df_pattern = detect_patterns(df_pattern)
    build_candle_pattern_chart(df_pattern, 'static/chart_candles.png', max_candles=60)

    # ---- Графики результатов фильтрации ----
    build_signal_chart(df_strat, 'static/chart_signals.png')
    build_rsi_chart(df_strat, 'static/chart_rsi.png')

    total_pnl = account.balance - account.initial_balance
    pnl_percent = (total_pnl / account.initial_balance) * 100

    trades_list = account.closed_trades

    return render_template('index.html',
                           symbol=symbol,
                           interval=interval,
                           lot_size=lot_size,
                           period=period,
                           balance=round(account.balance, 2),
                           initial_balance=account.initial_balance,
                           total_pnl=round(total_pnl, 2),
                           pnl_percent=round(pnl_percent, 2),
                           trades_count=len(account.closed_trades),
                           pattern_help=PATTERN_HELP)

@app.route('/start_live', methods=['POST'])
@csrf.exempt
def start_live():
    global live_account, live_running, live_thread
    if not live_running:
        live_account = LiveAccount(10000)
        live_running = True
        live_thread = threading.Thread(target=live_worker, args=(60,))
        live_thread.daemon = True
        live_thread.start()
        return "Live-тест запущен"
    return "Уже запущен"

@app.route('/stop_live', methods=['POST'])
@csrf.exempt
def stop_live():
    global live_running
    live_running = False
    if live_account:
        live_account.save_trades()
    return "Остановлен"

@app.route('/live_status')
def live_status():
    if live_account:
        return {
            'running': live_running,
            'balance': round(live_account.balance, 2),
            'trades': len(live_account.trades),
            'last_signal': last_live_signal,
            'position': live_account.position['type'] if live_account.position else None
        }
    return {'running': False, 'balance': 0, 'trades': 0, 'last_signal': None, 'position': None}

if __name__ == '__main__':
    app.run(debug=True)
