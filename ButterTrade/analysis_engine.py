"""
🧈 ButterTrade Pro v6.0 - Analysis Engine
Technical Analysis | Pattern Detection | AI Assistant | Trade Simulator
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
import json


class TechnicalIndicators:
    """All technical indicator calculations"""
    
    @staticmethod
    def sma(data: pd.DataFrame, period: int) -> pd.Series:
        return data['Close'].rolling(window=period).mean()
    
    @staticmethod
    def ema(data: pd.DataFrame, period: int) -> pd.Series:
        return data['Close'].ewm(span=period, adjust=False).mean()
    
    @staticmethod
    def rsi(data: pd.DataFrame, period: int = 14) -> pd.Series:
        delta = data['Close'].diff()
        gain = delta.where(delta > 0, 0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / (loss + 1e-10)
        return 100 - (100 / (1 + rs))
    
    @staticmethod
    def macd(data: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9):
        ema_fast = data['Close'].ewm(span=fast, adjust=False).mean()
        ema_slow = data['Close'].ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    
    @staticmethod
    def bollinger(data: pd.DataFrame, period: int = 20, std_mult: float = 2):
        sma = data['Close'].rolling(window=period).mean()
        std = data['Close'].rolling(window=period).std()
        upper = sma + (std * std_mult)
        lower = sma - (std * std_mult)
        return upper, sma, lower
    
    @staticmethod
    def atr(data: pd.DataFrame, period: int = 14) -> pd.Series:
        tr = pd.concat([
            data['High'] - data['Low'],
            abs(data['High'] - data['Close'].shift()),
            abs(data['Low'] - data['Close'].shift())
        ], axis=1).max(axis=1)
        return tr.rolling(period).mean()
    
    @staticmethod
    def stochastic(data: pd.DataFrame, k_period: int = 14, d_period: int = 3):
        low_min = data['Low'].rolling(window=k_period).min()
        high_max = data['High'].rolling(window=k_period).max()
        k = 100 * ((data['Close'] - low_min) / (high_max - low_min + 1e-10))
        d = k.rolling(window=d_period).mean()
        return k, d
    
    @staticmethod
    def adx(data: pd.DataFrame, period: int = 14):
        plus_dm = data['High'].diff().clip(lower=0)
        minus_dm = (-data['Low'].diff()).clip(lower=0)
        
        tr = TechnicalIndicators.atr(data, 1)
        atr_period = tr.rolling(period).mean()
        
        plus_di = 100 * (plus_dm.rolling(period).mean() / (atr_period + 1e-10))
        minus_di = 100 * (minus_dm.rolling(period).mean() / (atr_period + 1e-10))
        
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
        adx = dx.rolling(period).mean()
        
        return adx, plus_di, minus_di
    
    @staticmethod
    def vwap(data: pd.DataFrame) -> pd.Series:
        typical_price = (data['High'] + data['Low'] + data['Close']) / 3
        return (typical_price * data['Volume']).cumsum() / data['Volume'].cumsum()
    
    @staticmethod
    def obv(data: pd.DataFrame) -> pd.Series:
        return (np.sign(data['Close'].diff()) * data['Volume']).fillna(0).cumsum()
    
    @staticmethod
    def williams_r(data: pd.DataFrame, period: int = 14) -> pd.Series:
        high_max = data['High'].rolling(window=period).max()
        low_min = data['Low'].rolling(window=period).min()
        return -100 * ((high_max - data['Close']) / (high_max - low_min + 1e-10))
    
    @staticmethod
    def cci(data: pd.DataFrame, period: int = 20) -> pd.Series:
        tp = (data['High'] + data['Low'] + data['Close']) / 3
        sma = tp.rolling(window=period).mean()
        mad = tp.rolling(window=period).apply(lambda x: np.abs(x - x.mean()).mean())
        return (tp - sma) / (0.015 * mad + 1e-10)


class PatternDetector:
    """AI-powered chart pattern detection"""
    
    @staticmethod
    def find_pivots(data: pd.DataFrame, left: int = 5, right: int = 5) -> Tuple[List, List]:
        highs, lows = [], []
        high_vals = data['High'].values
        low_vals = data['Low'].values
        
        for i in range(left, len(data) - right):
            # Pivot high
            if high_vals[i] == max(high_vals[i-left:i+right+1]):
                highs.append({'idx': i, 'price': high_vals[i], 'date': data.index[i]})
            # Pivot low
            if low_vals[i] == min(low_vals[i-left:i+right+1]):
                lows.append({'idx': i, 'price': low_vals[i], 'date': data.index[i]})
        
        return highs, lows
    
    @staticmethod
    def find_support_resistance(data: pd.DataFrame, num_levels: int = 4) -> Dict:
        highs, lows = PatternDetector.find_pivots(data, left=3, right=3)
        current = data['Close'].iloc[-1]
        
        # Cluster nearby levels
        def cluster_levels(pivots, threshold=0.02):
            if not pivots:
                return []
            prices = sorted([p['price'] for p in pivots])
            clusters = []
            cluster = [prices[0]]
            
            for p in prices[1:]:
                if (p - cluster[0]) / cluster[0] < threshold:
                    cluster.append(p)
                else:
                    clusters.append(np.mean(cluster))
                    cluster = [p]
            clusters.append(np.mean(cluster))
            return clusters
        
        resistance_levels = [p for p in cluster_levels(highs) if p > current][:num_levels]
        support_levels = [p for p in cluster_levels(lows) if p < current][-num_levels:]
        
        return {
            'resistance': [{'price': round(r, 2), 'distance_pct': round((r/current - 1) * 100, 1)} for r in sorted(resistance_levels)],
            'support': [{'price': round(s, 2), 'distance_pct': round((s/current - 1) * 100, 1)} for s in sorted(support_levels, reverse=True)],
        }
    
    @staticmethod
    def detect_patterns(data: pd.DataFrame, ticker: str) -> List[Dict]:
        if len(data) < 50:
            return []
        
        patterns = []
        closes = data['Close'].values
        highs = data['High'].values
        lows = data['Low'].values
        current = closes[-1]
        
        pivot_highs, pivot_lows = PatternDetector.find_pivots(data)
        
        # Double Bottom
        if len(pivot_lows) >= 2:
            l1, l2 = pivot_lows[-2], pivot_lows[-1]
            if abs(l1['price'] - l2['price']) / l1['price'] < 0.03:
                neckline = max(highs[l1['idx']:l2['idx']+1]) if l2['idx'] > l1['idx'] else current * 1.05
                target = neckline + (neckline - l1['price'])
                if target > current:
                    patterns.append({
                        'pattern': 'Double Bottom', 'ticker': ticker, 'bias': 'bullish',
                        'target': round(target, 2), 'current': round(current, 2),
                        'potential': round((target/current - 1) * 100, 1),
                        'reliability': 78, 'description': 'Bullish reversal pattern with two equal lows'
                    })
        
        # Double Top
        if len(pivot_highs) >= 2:
            h1, h2 = pivot_highs[-2], pivot_highs[-1]
            if abs(h1['price'] - h2['price']) / h1['price'] < 0.03:
                neckline = min(lows[h1['idx']:h2['idx']+1]) if h2['idx'] > h1['idx'] else current * 0.95
                target = neckline - (h1['price'] - neckline)
                patterns.append({
                    'pattern': 'Double Top', 'ticker': ticker, 'bias': 'bearish',
                    'target': round(target, 2), 'current': round(current, 2),
                    'potential': round((target/current - 1) * 100, 1),
                    'reliability': 75, 'description': 'Bearish reversal pattern with two equal highs'
                })
        
        # Head & Shoulders
        if len(pivot_highs) >= 3:
            left, head, right = pivot_highs[-3], pivot_highs[-2], pivot_highs[-1]
            if head['price'] > left['price'] and head['price'] > right['price']:
                if abs(left['price'] - right['price']) / left['price'] < 0.05:
                    neckline = min(lows[-30:])
                    target = neckline - (head['price'] - neckline)
                    patterns.append({
                        'pattern': 'Head & Shoulders', 'ticker': ticker, 'bias': 'bearish',
                        'target': round(target, 2), 'current': round(current, 2),
                        'potential': round((target/current - 1) * 100, 1),
                        'reliability': 83, 'description': 'Classic bearish reversal with head higher than shoulders'
                    })
        
        # Inverse Head & Shoulders
        if len(pivot_lows) >= 3:
            left, head, right = pivot_lows[-3], pivot_lows[-2], pivot_lows[-1]
            if head['price'] < left['price'] and head['price'] < right['price']:
                if abs(left['price'] - right['price']) / left['price'] < 0.05:
                    neckline = max(highs[-30:])
                    target = neckline + (neckline - head['price'])
                    if target > current:
                        patterns.append({
                            'pattern': 'Inverse Head & Shoulders', 'ticker': ticker, 'bias': 'bullish',
                            'target': round(target, 2), 'current': round(current, 2),
                            'potential': round((target/current - 1) * 100, 1),
                            'reliability': 83, 'description': 'Bullish reversal with head lower than shoulders'
                        })
        
        # Ascending Triangle
        if len(pivot_lows) >= 3:
            recent_lows = [l['price'] for l in pivot_lows[-4:]]
            if all(recent_lows[i] < recent_lows[i+1] for i in range(len(recent_lows)-1)):
                resistance = max(highs[-20:])
                if current >= resistance * 0.97:
                    height = resistance - min(recent_lows)
                    target = resistance + height
                    patterns.append({
                        'pattern': 'Ascending Triangle', 'ticker': ticker, 'bias': 'bullish',
                        'target': round(target, 2), 'current': round(current, 2),
                        'potential': round((target/current - 1) * 100, 1),
                        'reliability': 72, 'description': 'Higher lows approaching flat resistance'
                    })
        
        # Bull Flag
        if len(closes) > 25:
            pole_start = closes[-25]
            pole_end = max(closes[-25:-10])
            flag_range = max(closes[-10:]) - min(closes[-10:])
            pole_height = pole_end - pole_start
            
            if pole_height > 0 and flag_range < pole_height * 0.4:
                target = current + pole_height
                patterns.append({
                    'pattern': 'Bull Flag', 'ticker': ticker, 'bias': 'bullish',
                    'target': round(target, 2), 'current': round(current, 2),
                    'potential': round((target/current - 1) * 100, 1),
                    'reliability': 67, 'description': 'Consolidation after strong upward move'
                })
        
        return patterns
    
    @staticmethod
    def detect_candlestick(data: pd.DataFrame) -> List[Dict]:
        if len(data) < 3:
            return []
        
        patterns = []
        c = data.iloc[-1]
        p = data.iloc[-2]
        
        body = abs(c['Close'] - c['Open'])
        upper_wick = c['High'] - max(c['Open'], c['Close'])
        lower_wick = min(c['Open'], c['Close']) - c['Low']
        total_range = c['High'] - c['Low']
        
        if total_range > 0:
            # Hammer
            if lower_wick > body * 2 and upper_wick < body * 0.3:
                patterns.append({'pattern': 'Hammer', 'bias': 'bullish', 'reliability': 65})
            
            # Inverted Hammer
            if upper_wick > body * 2 and lower_wick < body * 0.3:
                patterns.append({'pattern': 'Inverted Hammer', 'bias': 'bullish' if c['Close'] > p['Close'] else 'bearish', 'reliability': 55})
            
            # Doji
            if body < total_range * 0.1:
                patterns.append({'pattern': 'Doji', 'bias': 'neutral', 'reliability': 50})
            
            # Engulfing
            prev_body = abs(p['Close'] - p['Open'])
            if body > prev_body * 1.3:
                if c['Close'] > c['Open'] and p['Close'] < p['Open']:
                    patterns.append({'pattern': 'Bullish Engulfing', 'bias': 'bullish', 'reliability': 75})
                elif c['Close'] < c['Open'] and p['Close'] > p['Open']:
                    patterns.append({'pattern': 'Bearish Engulfing', 'bias': 'bearish', 'reliability': 75})
        
        return patterns


class SignalGenerator:
    """Generate trading signals with explanations"""
    
    def __init__(self):
        self.ti = TechnicalIndicators()
    
    def add_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        data = data.copy()
        
        # Moving Averages
        data['SMA_10'] = self.ti.sma(data, 10)
        data['SMA_20'] = self.ti.sma(data, 20)
        data['SMA_50'] = self.ti.sma(data, 50)
        data['SMA_200'] = self.ti.sma(data, 200)
        data['EMA_9'] = self.ti.ema(data, 9)
        data['EMA_21'] = self.ti.ema(data, 21)
        
        # Momentum
        data['RSI'] = self.ti.rsi(data)
        macd, signal, hist = self.ti.macd(data)
        data['MACD'] = macd
        data['MACD_Signal'] = signal
        data['MACD_Hist'] = hist
        
        # Volatility
        bb_upper, bb_mid, bb_lower = self.ti.bollinger(data)
        data['BB_Upper'] = bb_upper
        data['BB_Mid'] = bb_mid
        data['BB_Lower'] = bb_lower
        data['ATR'] = self.ti.atr(data)
        
        # Other
        stoch_k, stoch_d = self.ti.stochastic(data)
        data['Stoch_K'] = stoch_k
        data['Stoch_D'] = stoch_d
        adx, plus_di, minus_di = self.ti.adx(data)
        data['ADX'] = adx
        data['Plus_DI'] = plus_di
        data['Minus_DI'] = minus_di
        data['VWAP'] = self.ti.vwap(data)
        data['OBV'] = self.ti.obv(data)
        data['Williams_R'] = self.ti.williams_r(data)
        data['CCI'] = self.ti.cci(data)
        data['Volume_SMA'] = data['Volume'].rolling(20).mean()
        
        return data
    
    def analyze(self, data: pd.DataFrame, ticker: str) -> Dict:
        if len(data) < 50:
            return {'error': 'Insufficient data', 'ticker': ticker}
        
        data = self.add_indicators(data)
        latest = data.iloc[-1]
        prev = data.iloc[-2]
        
        signals = []
        score = 5
        
        # Trend Analysis
        trend_up = latest['Close'] > latest['SMA_50'] > latest['SMA_200'] if not pd.isna(latest['SMA_200']) else latest['Close'] > latest['SMA_50']
        trend_down = latest['Close'] < latest['SMA_50'] < latest['SMA_200'] if not pd.isna(latest['SMA_200']) else latest['Close'] < latest['SMA_50']
        
        if trend_up:
            signals.append({'type': 'bullish', 'signal': 'Uptrend Confirmed', 'reason': 'Price above key moving averages', 'strength': 'strong', 'category': 'trend'})
            score += 1
        elif trend_down:
            signals.append({'type': 'bearish', 'signal': 'Downtrend', 'reason': 'Price below key moving averages', 'strength': 'strong', 'category': 'trend'})
            score -= 1
        
        # RSI
        rsi = latest['RSI']
        if not pd.isna(rsi):
            if rsi < 30:
                signals.append({'type': 'bullish', 'signal': f'RSI Oversold ({rsi:.0f})', 'reason': 'Potential reversal zone', 'strength': 'strong', 'category': 'momentum'})
                score += 2
            elif rsi < 40:
                signals.append({'type': 'bullish', 'signal': f'RSI Near Oversold ({rsi:.0f})', 'reason': 'Approaching bounce zone', 'strength': 'moderate', 'category': 'momentum'})
                score += 1
            elif rsi > 70:
                signals.append({'type': 'bearish', 'signal': f'RSI Overbought ({rsi:.0f})', 'reason': 'Extended, may pullback', 'strength': 'moderate', 'category': 'momentum'})
                score -= 1
        
        # MACD
        if not pd.isna(latest['MACD']) and not pd.isna(prev['MACD']):
            if prev['MACD'] < prev['MACD_Signal'] and latest['MACD'] > latest['MACD_Signal']:
                signals.append({'type': 'bullish', 'signal': 'MACD Bullish Cross', 'reason': 'Momentum shifting positive', 'strength': 'strong', 'category': 'momentum'})
                score += 2
            elif prev['MACD'] > prev['MACD_Signal'] and latest['MACD'] < latest['MACD_Signal']:
                signals.append({'type': 'bearish', 'signal': 'MACD Bearish Cross', 'reason': 'Momentum shifting negative', 'strength': 'strong', 'category': 'momentum'})
                score -= 1
            
            # Histogram
            if latest['MACD_Hist'] > prev['MACD_Hist'] and latest['MACD_Hist'] > 0:
                signals.append({'type': 'bullish', 'signal': 'MACD Histogram Rising', 'reason': 'Bullish momentum increasing', 'strength': 'moderate', 'category': 'momentum'})
        
        # Bollinger Bands
        if not pd.isna(latest['BB_Lower']):
            if latest['Close'] < latest['BB_Lower']:
                signals.append({'type': 'bullish', 'signal': 'Below Lower Bollinger', 'reason': 'Oversold, mean reversion expected', 'strength': 'strong', 'category': 'volatility'})
                score += 1
            elif latest['Close'] > latest['BB_Upper']:
                signals.append({'type': 'bearish', 'signal': 'Above Upper Bollinger', 'reason': 'Extended, may revert to mean', 'strength': 'moderate', 'category': 'volatility'})
        
        # Volume
        vol_ratio = latest['Volume'] / latest['Volume_SMA'] if latest['Volume_SMA'] and latest['Volume_SMA'] > 0 else 1
        if vol_ratio > 2:
            direction = 'bullish' if latest['Close'] > prev['Close'] else 'bearish'
            signals.append({'type': direction, 'signal': f'Volume Surge ({vol_ratio:.1f}x avg)', 'reason': 'High institutional interest', 'strength': 'strong', 'category': 'volume'})
            score += 1 if direction == 'bullish' else -1
        
        # ADX Trend Strength
        if not pd.isna(latest['ADX']):
            if latest['ADX'] > 25:
                direction = 'bullish' if latest['Plus_DI'] > latest['Minus_DI'] else 'bearish'
                signals.append({'type': direction, 'signal': f'Strong Trend (ADX {latest["ADX"]:.0f})', 'reason': f'{"Bullish" if direction == "bullish" else "Bearish"} trend has strength', 'strength': 'moderate', 'category': 'trend'})
        
        # Golden/Death Cross
        if not pd.isna(prev['SMA_50']) and not pd.isna(prev['SMA_200']):
            if prev['SMA_50'] < prev['SMA_200'] and latest['SMA_50'] > latest['SMA_200']:
                signals.append({'type': 'bullish', 'signal': '🌟 GOLDEN CROSS', 'reason': 'Major long-term bullish signal', 'strength': 'very_strong', 'category': 'trend'})
                score += 3
            elif prev['SMA_50'] > prev['SMA_200'] and latest['SMA_50'] < latest['SMA_200']:
                signals.append({'type': 'bearish', 'signal': '💀 DEATH CROSS', 'reason': 'Major long-term bearish signal', 'strength': 'very_strong', 'category': 'trend'})
                score -= 2
        
        # Stochastic
        if not pd.isna(latest['Stoch_K']):
            if latest['Stoch_K'] < 20 and latest['Stoch_K'] > prev['Stoch_K']:
                signals.append({'type': 'bullish', 'signal': 'Stochastic Oversold Reversal', 'reason': 'Momentum turning up from oversold', 'strength': 'moderate', 'category': 'momentum'})
                score += 1
        
        score = max(0, min(10, score))
        
        # Support/Resistance
        sr = PatternDetector.find_support_resistance(data)
        
        # Patterns
        chart_patterns = PatternDetector.detect_patterns(data, ticker)
        candle_patterns = PatternDetector.detect_candlestick(data)
        
        # Trade Setup
        atr = latest['ATR'] if not pd.isna(latest['ATR']) else latest['Close'] * 0.02
        entry = latest['Close']
        stop = entry - (atr * 2)
        t1 = entry + (atr * 2)
        t2 = entry + (atr * 3.5)
        t3 = entry + (atr * 5)
        risk = entry - stop
        reward = t2 - entry
        
        # Position sizing suggestion (based on 2% risk)
        account_risk = 0.02
        
        # Recommendation
        if score >= 8:
            rec = {'action': 'STRONG BUY', 'confidence': 'High', 'color': 'green'}
        elif score >= 6:
            rec = {'action': 'BUY', 'confidence': 'Moderate', 'color': 'green'}
        elif score >= 4:
            rec = {'action': 'HOLD', 'confidence': 'Neutral', 'color': 'yellow'}
        elif score >= 2:
            rec = {'action': 'CAUTION', 'confidence': 'Low', 'color': 'orange'}
        else:
            rec = {'action': 'AVOID', 'confidence': 'High', 'color': 'red'}
        
        return {
            'ticker': ticker,
            'price': round(latest['Close'], 2),
            'prev_close': round(prev['Close'], 2),
            'change': round(latest['Close'] - prev['Close'], 2),
            'change_pct': round((latest['Close'] - prev['Close']) / prev['Close'] * 100, 2),
            'score': score,
            'recommendation': rec,
            'signals': signals,
            'indicators': {
                'rsi': round(rsi, 1) if not pd.isna(rsi) else None,
                'macd': round(latest['MACD'], 3) if not pd.isna(latest['MACD']) else None,
                'macd_signal': round(latest['MACD_Signal'], 3) if not pd.isna(latest['MACD_Signal']) else None,
                'macd_hist': round(latest['MACD_Hist'], 3) if not pd.isna(latest['MACD_Hist']) else None,
                'stoch_k': round(latest['Stoch_K'], 1) if not pd.isna(latest['Stoch_K']) else None,
                'stoch_d': round(latest['Stoch_D'], 1) if not pd.isna(latest['Stoch_D']) else None,
                'adx': round(latest['ADX'], 1) if not pd.isna(latest['ADX']) else None,
                'atr': round(atr, 2),
                'volume_ratio': round(vol_ratio, 2),
                'williams_r': round(latest['Williams_R'], 1) if not pd.isna(latest['Williams_R']) else None,
                'cci': round(latest['CCI'], 1) if not pd.isna(latest['CCI']) else None,
                'bb_position': round((latest['Close'] - latest['BB_Lower']) / (latest['BB_Upper'] - latest['BB_Lower']) * 100, 1) if not pd.isna(latest['BB_Lower']) else None,
            },
            'trade_setup': {
                'entry': round(entry, 2),
                'stop_loss': round(stop, 2),
                'target_1': round(t1, 2),
                'target_2': round(t2, 2),
                'target_3': round(t3, 2),
                'risk_per_share': round(risk, 2),
                'reward_per_share': round(reward, 2),
                'risk_reward': f"1:{reward/risk:.1f}" if risk > 0 else "N/A",
                'stop_pct': round((stop/entry - 1) * 100, 1),
                'target_pct': round((t2/entry - 1) * 100, 1),
            },
            'support_resistance': sr,
            'patterns': chart_patterns,
            'candle_patterns': candle_patterns,
            'data': data,
        }


class TradeSimulator:
    """Paper trading simulator with performance tracking"""
    
    def __init__(self, starting_balance: float = 100000):
        self.starting_balance = starting_balance
        self.cash = starting_balance
        self.positions = []
        self.closed_trades = []
        self.trade_log = []
    
    def reset(self):
        self.cash = self.starting_balance
        self.positions = []
        self.closed_trades = []
        self.trade_log = []
    
    def get_position(self, ticker: str) -> Optional[dict]:
        for pos in self.positions:
            if pos['ticker'] == ticker:
                return pos
        return None
    
    def buy(self, ticker: str, shares: int, price: float, stop_loss: float = None, take_profit: float = None) -> dict:
        cost = shares * price
        
        if cost > self.cash:
            return {'success': False, 'error': 'Insufficient funds', 'required': cost, 'available': self.cash}
        
        # Check if already have position
        existing = self.get_position(ticker)
        if existing:
            # Add to position
            total_shares = existing['shares'] + shares
            total_cost = (existing['shares'] * existing['avg_price']) + cost
            existing['shares'] = total_shares
            existing['avg_price'] = total_cost / total_shares
            existing['stop_loss'] = stop_loss or existing.get('stop_loss')
            existing['take_profit'] = take_profit or existing.get('take_profit')
            self.cash -= cost
        else:
            # New position
            position = {
                'ticker': ticker,
                'shares': shares,
                'avg_price': price,
                'entry_date': datetime.now().strftime('%Y-%m-%d %H:%M'),
                'stop_loss': stop_loss,
                'take_profit': take_profit,
            }
            self.positions.append(position)
            self.cash -= cost
        
        self.trade_log.append({
            'action': 'BUY', 'ticker': ticker, 'shares': shares,
            'price': price, 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M')
        })
        
        return {'success': True, 'action': 'BUY', 'ticker': ticker, 'shares': shares, 'price': price, 'cost': cost}
    
    def sell(self, ticker: str, shares: int = None, price: float = None) -> dict:
        position = self.get_position(ticker)
        
        if not position:
            return {'success': False, 'error': f'No position in {ticker}'}
        
        sell_shares = shares if shares else position['shares']
        if sell_shares > position['shares']:
            return {'success': False, 'error': f'Only have {position["shares"]} shares'}
        
        sell_price = price if price else position['avg_price']  # Would get market price in real app
        proceeds = sell_shares * sell_price
        
        pnl = (sell_price - position['avg_price']) * sell_shares
        pnl_pct = (sell_price / position['avg_price'] - 1) * 100
        
        trade = {
            'ticker': ticker,
            'shares': sell_shares,
            'entry_price': position['avg_price'],
            'exit_price': sell_price,
            'entry_date': position['entry_date'],
            'exit_date': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'pnl': round(pnl, 2),
            'pnl_pct': round(pnl_pct, 2),
            'win': pnl > 0,
        }
        self.closed_trades.append(trade)
        
        self.trade_log.append({
            'action': 'SELL', 'ticker': ticker, 'shares': sell_shares,
            'price': sell_price, 'pnl': pnl, 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M')
        })
        
        self.cash += proceeds
        
        if sell_shares >= position['shares']:
            self.positions.remove(position)
        else:
            position['shares'] -= sell_shares
        
        return {'success': True, 'action': 'SELL', 'trade': trade}
    
    def get_portfolio_value(self, get_price_func) -> float:
        value = self.cash
        for pos in self.positions:
            current_price = get_price_func(pos['ticker'])
            value += pos['shares'] * current_price
        return value
    
    def get_positions_with_pnl(self, get_price_func) -> List[dict]:
        positions = []
        for pos in self.positions:
            current_price = get_price_func(pos['ticker'])
            pnl = (current_price - pos['avg_price']) * pos['shares']
            pnl_pct = (current_price / pos['avg_price'] - 1) * 100
            positions.append({
                **pos,
                'current_price': current_price,
                'market_value': current_price * pos['shares'],
                'pnl': round(pnl, 2),
                'pnl_pct': round(pnl_pct, 2),
            })
        return positions
    
    def get_performance_stats(self) -> dict:
        if not self.closed_trades:
            return {
                'total_trades': 0, 'wins': 0, 'losses': 0, 'win_rate': 0,
                'total_pnl': 0, 'avg_pnl': 0, 'avg_win': 0, 'avg_loss': 0,
                'largest_win': 0, 'largest_loss': 0, 'profit_factor': 0,
            }
        
        wins = [t for t in self.closed_trades if t['pnl'] > 0]
        losses = [t for t in self.closed_trades if t['pnl'] <= 0]
        
        total_wins = sum(t['pnl'] for t in wins) if wins else 0
        total_losses = abs(sum(t['pnl'] for t in losses)) if losses else 0
        
        return {
            'total_trades': len(self.closed_trades),
            'wins': len(wins),
            'losses': len(losses),
            'win_rate': round(len(wins) / len(self.closed_trades) * 100, 1),
            'total_pnl': round(sum(t['pnl'] for t in self.closed_trades), 2),
            'avg_pnl': round(np.mean([t['pnl'] for t in self.closed_trades]), 2),
            'avg_pnl_pct': round(np.mean([t['pnl_pct'] for t in self.closed_trades]), 2),
            'avg_win': round(np.mean([t['pnl'] for t in wins]), 2) if wins else 0,
            'avg_loss': round(np.mean([t['pnl'] for t in losses]), 2) if losses else 0,
            'largest_win': max([t['pnl'] for t in wins]) if wins else 0,
            'largest_loss': min([t['pnl'] for t in losses]) if losses else 0,
            'profit_factor': round(total_wins / total_losses, 2) if total_losses > 0 else float('inf'),
            'best_trade': max(self.closed_trades, key=lambda x: x['pnl']) if self.closed_trades else None,
            'worst_trade': min(self.closed_trades, key=lambda x: x['pnl']) if self.closed_trades else None,
        }


class MyButterAI:
    """AI Assistant - MyButter"""
    
    def __init__(self, data_engine, signal_gen):
        self.de = data_engine
        self.sg = signal_gen
        self.commands = {
            'analyze': self._cmd_analyze,
            'breakouts': self._cmd_breakouts,
            'oversold': self._cmd_oversold,
            'overbought': self._cmd_overbought,
            'picks': self._cmd_picks,
            'sectors': self._cmd_sectors,
            'sentiment': self._cmd_sentiment,
            'vix': self._cmd_vix,
            'help': self._cmd_help,
        }
    
    def process(self, query: str) -> dict:
        q = query.lower().strip()
        
        # Check for ticker analysis
        for ticker in self.de.universe:
            if ticker.lower() in q.split():
                return {'type': 'analysis', 'content': self._analyze_ticker(ticker)}
        
        # Check commands
        for cmd, func in self.commands.items():
            if cmd in q:
                return func(q)
        
        # Default help
        return self._cmd_help(q)
    
    def _analyze_ticker(self, ticker: str) -> str:
        data = self.de.get_stock_data(ticker, period="3mo")
        if data.empty:
            return f"❌ Could not fetch data for {ticker}"
        
        a = self.sg.analyze(data, ticker)
        if 'error' in a:
            return f"❌ {a['error']}"
        
        signals_text = "\n".join([f"  • {s['signal']}" for s in a['signals'][:4]])
        
        return f"""🧈 **{ticker} Analysis**

**Price:** ${a['price']:,.2f} ({a['change_pct']:+.2f}%)
**AI Score:** {a['score']}/10 → **{a['recommendation']['action']}**

**Key Signals:**
{signals_text}

**Trade Setup:**
  Entry: ${a['trade_setup']['entry']}
  Stop: ${a['trade_setup']['stop_loss']} ({a['trade_setup']['stop_pct']}%)
  Target: ${a['trade_setup']['target_2']} ({a['trade_setup']['target_pct']}%)
  R:R: {a['trade_setup']['risk_reward']}

**Indicators:**
  RSI: {a['indicators']['rsi'] or 'N/A'} | ADX: {a['indicators']['adx'] or 'N/A'}"""
    
    def _cmd_analyze(self, q: str) -> dict:
        return {'type': 'text', 'content': "📊 Tell me a ticker to analyze, e.g., 'analyze NVDA'"}
    
    def _cmd_breakouts(self, q: str) -> dict:
        breakouts = []
        for t in self.de.universe[:30]:
            data = self.de.get_stock_data(t, period="1mo")
            if not data.empty and len(data) > 15:
                high_20 = data['High'].tail(20).max()
                if data['Close'].iloc[-1] >= high_20 * 0.98:
                    q = self.de.get_quote(t)
                    breakouts.append(f"**{t}** ${q.get('price', 0):.2f} ({q.get('change_pct', 0):+.1f}%)")
        
        content = "🚀 **Stocks Breaking Out:**\n" + ("\n".join(breakouts[:8]) if breakouts else "No breakouts detected")
        return {'type': 'text', 'content': content}
    
    def _cmd_oversold(self, q: str) -> dict:
        oversold = []
        for t in self.de.universe[:30]:
            data = self.de.get_stock_data(t, period="1mo")
            if not data.empty:
                rsi = TechnicalIndicators.rsi(data).iloc[-1]
                if not pd.isna(rsi) and rsi < 35:
                    oversold.append(f"**{t}** RSI: {rsi:.0f}")
        
        content = "📉 **Oversold Stocks (RSI < 35):**\n" + ("\n".join(oversold[:8]) if oversold else "None found")
        return {'type': 'text', 'content': content}
    
    def _cmd_overbought(self, q: str) -> dict:
        overbought = []
        for t in self.de.universe[:30]:
            data = self.de.get_stock_data(t, period="1mo")
            if not data.empty:
                rsi = TechnicalIndicators.rsi(data).iloc[-1]
                if not pd.isna(rsi) and rsi > 70:
                    overbought.append(f"**{t}** RSI: {rsi:.0f}")
        
        content = "📈 **Overbought Stocks (RSI > 70):**\n" + ("\n".join(overbought[:8]) if overbought else "None found")
        return {'type': 'text', 'content': content}
    
    def _cmd_picks(self, q: str) -> dict:
        picks = self.de.get_ai_picks(5)
        lines = [f"#{p['rank']} **{p['ticker']}** Score: {p['score']} | {p['signal']}" for p in picks]
        return {'type': 'text', 'content': "🎯 **Top AI Picks:**\n" + "\n".join(lines)}
    
    def _cmd_sectors(self, q: str) -> dict:
        perf = self.de.get_sector_performance()
        lines = [f"• {s}: {d['change']:+.2f}%" for s, d in sorted(perf.items(), key=lambda x: x[1]['change'], reverse=True)]
        return {'type': 'text', 'content': "📊 **Sector Performance:**\n" + "\n".join(lines)}
    
    def _cmd_sentiment(self, q: str) -> dict:
        fg = self.de.get_fear_greed()
        emoji = "😱" if fg['value'] < 30 else "😰" if fg['value'] < 45 else "😐" if fg['value'] < 55 else "😊" if fg['value'] < 75 else "🤑"
        return {'type': 'text', 'content': f"{emoji} **Fear & Greed Index:** {fg['value']} - {fg['label']}"}
    
    def _cmd_vix(self, q: str) -> dict:
        vix = self.de.get_vix()
        emoji = "😴" if vix['price'] < 15 else "😐" if vix['price'] < 20 else "😰" if vix['price'] < 30 else "😱"
        return {'type': 'text', 'content': f"{emoji} **VIX:** {vix['price']:.2f} ({vix.get('change_pct', 0):+.2f}%) - {vix.get('level', 'Moderate')} Volatility"}
    
    def _cmd_help(self, q: str) -> dict:
        return {'type': 'text', 'content': """🧈 **MyButter Commands:**

• **[TICKER]** - Analyze any stock (e.g., "NVDA")
• **breakouts** - Find stocks breaking out
• **oversold** - RSI < 35 stocks
• **overbought** - RSI > 70 stocks
• **picks** - Top AI recommendations
• **sectors** - Sector performance
• **sentiment** - Fear & Greed Index
• **vix** - Volatility index
• **help** - Show this menu"""}


# Create instances
signal_generator = SignalGenerator()
