import csv
import os
from datetime import datetime

class TradingAccount:
    def __init__(self, initial_balance=10000.0, lot_size=0.01):
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.lot_size = lot_size
        self.open_positions = []
        self.closed_trades = []
    
    def open_position(self, signal, price, date, pair='EURUSD'):
        # signal: 'buy' (только длинные позиции)
        if signal == 'buy':
            position = {
                'id': len(self.open_positions) + len(self.closed_trades) + 1,
                'pair': pair,
                'type': 'long',
                'lot': self.lot_size,
                'open_price': price,
                'open_date': date,
                'close_price': None,
                'close_date': None,
                'pnl': None
            }
            self.open_positions.append(position)
            return position
        return None
    
    def close_position(self, position, exit_price, exit_date):
        if position['type'] == 'long':
            pnl = (exit_price - position['open_price']) * position['lot'] * 100000
        else:
            pnl = (position['open_price'] - exit_price) * position['lot'] * 100000
        
        position['close_price'] = exit_price
        position['close_date'] = exit_date
        position['pnl'] = pnl
        
        self.balance += pnl
        self.closed_trades.append(position)
        self.open_positions.remove(position)
        return pnl
    
    def save_trades_to_csv(self, filename):
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['id', 'pair', 'type', 'lot',
                                                   'open_price', 'open_date',
                                                   'close_price', 'close_date', 'pnl'])
            writer.writeheader()
            for trade in self.closed_trades:
                trade_copy = trade.copy()
                trade_copy['open_date'] = trade_copy['open_date'].strftime('%Y-%m-%d %H:%M:%S')
                if trade_copy['close_date']:
                    trade_copy['close_date'] = trade_copy['close_date'].strftime('%Y-%m-%d %H:%M:%S')
                writer.writerow(trade_copy)