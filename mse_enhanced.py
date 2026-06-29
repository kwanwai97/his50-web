#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MSE Enhanced Module - P2 Strategy Enhancement
- Multi-timeframe signal overlay (1min/5min/15min)
- ML prediction model (using historical CSV data)
- Dynamic TP/SL adjustment based on win rate

This module does NOT modify any existing strategy code.
It adds new signals alongside the existing MultiSignalEngine.
"""

import datetime
import os
import csv
import math
from collections import deque

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


class MultiTimeframeAnalyzer:
    """
    Multi-timeframe price analyzer.
    Maintains rolling price windows at 1-min, 5-min, 15-min granularity.
    Generates trend alignment signals when all three timeframes agree.
    """

    def __init__(self):
        self.price_history = deque(maxlen=900)  # ~15 minutes of 1s data
        self.ts_history = deque(maxlen=900)
        self.tf_config = {
            '1min': 60,
            '5min': 300,
            '15min': 900,
        }
        self.signals = {}
        self.alignment_score = 0.0
        self.alignment_dir = None

    def record(self, price, timestamp=None):
        if timestamp is None:
            timestamp = datetime.datetime.now()
        self.price_history.append(price)
        self.ts_history.append(timestamp)

    def _ema(self, prices, period):
        if len(prices) < period:
            return prices[-1] if prices else 0
        k = 2.0 / (period + 1)
        ema = prices[0]
        for p in prices[1:]:
            ema = p * k + ema * (1 - k)
        return ema

    def _get_tf_prices(self, tf_seconds):
        if len(self.ts_history) < 2:
            return []
        now = self.ts_history[-1]
        cutoff = now - datetime.timedelta(seconds=tf_seconds)
        prices = []
        for ts, p in zip(self.ts_history, self.price_history):
            if ts >= cutoff:
                prices.append(p)
        return prices

    def scan(self):
        self.signals = {}
        for tf_name, tf_secs in self.tf_config.items():
            prices = self._get_tf_prices(tf_secs)
            if len(prices) < 10:
                self.signals[tf_name] = {'dir': 'neutral', 'ema_short': 0, 'ema_long': 0}
                continue
            ema_short = self._ema(prices, min(10, len(prices)))
            ema_long = self._ema(prices, min(30, len(prices)))
            if ema_short > ema_long * 1.0005:
                direction = 'bull'
            elif ema_short < ema_long * 0.9995:
                direction = 'bear'
            else:
                direction = 'neutral'
            self.signals[tf_name] = {
                'dir': direction,
                'ema_short': ema_short,
                'ema_long': ema_long,
            }

        dirs = [s['dir'] for s in self.signals.values()]
        bull_count = sum(1 for d in dirs if d == 'bull')
        bear_count = sum(1 for d in dirs if d == 'bear')

        if bull_count == 3:
            self.alignment_score = 1.0
            self.alignment_dir = 'buy'
        elif bear_count == 3:
            self.alignment_score = 1.0
            self.alignment_dir = 'sell'
        elif bull_count == 2:
            self.alignment_score = 0.6
            self.alignment_dir = 'buy'
        elif bear_count == 2:
            self.alignment_score = 0.6
            self.alignment_dir = 'sell'
        else:
            self.alignment_score = 0.0
            self.alignment_dir = None

    def get_signal(self):
        if self.alignment_dir and self.alignment_score > 0:
            return self.alignment_dir, self.alignment_score, self.signals
        return None, 0.0, self.signals


class MLPredictor:
    """
    Lightweight ML predictor using historical trade log data.
    Uses logistic regression on price features to predict next-direction probability.
    Falls back gracefully if numpy is not available.
    """

    def __init__(self, working_dir=None):
        if working_dir is None:
            working_dir = os.path.dirname(os.path.abspath(__file__))
        self.working_dir = working_dir
        self.weights = None
        self.bias = 0.0
        self.is_trained = False
        self.train_sample_count = 0
        self.accuracy = 0.0

    def _extract_features(self, prices):
        if len(prices) < 5:
            return None
        recent = prices[-20:] if len(prices) >= 20 else prices
        ret_1 = (prices[-1] - prices[-2]) / prices[-2] if len(prices) >= 2 else 0
        ret_5 = (prices[-1] - prices[-5]) / prices[-5] if len(prices) >= 5 else 0
        mean = sum(recent) / len(recent)
        variance = sum((p - mean) ** 2 for p in recent) / len(recent)
        std = math.sqrt(variance) if variance > 0 else 1.0
        z_score = (prices[-1] - mean) / std if std > 0 else 0
        momentum = sum(1 for i in range(1, len(recent)) if recent[i] > recent[i-1]) - \
                   sum(1 for i in range(1, len(recent)) if recent[i] < recent[i-1])
        momentum_norm = momentum / len(recent) if recent else 0
        return [ret_1, ret_5, z_score, momentum_norm]

    def _sigmoid(self, z):
        if z > 35:
            return 1.0
        if z < -35:
            return 0.0
        return 1.0 / (1.0 + math.exp(-z))

    def train_from_csv(self):
        """Train on historical market_data CSV files"""
        data_dir = os.path.join(self.working_dir, "market_data")
        if not os.path.exists(data_dir):
            return False

        all_prices = []
        for fname in sorted(os.listdir(data_dir)):
            if not fname.endswith('.csv'):
                continue
            filepath = os.path.join(data_dir, fname)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        p = row.get('price', '')
                        if p:
                            try:
                                all_prices.append(float(p))
                            except ValueError:
                                pass
            except Exception:
                continue

        if len(all_prices) < 100:
            return False

        X = []
        y = []
        for i in range(20, len(all_prices)):
            window = all_prices[:i+1]
            feat = self._extract_features(window)
            if feat is None:
                continue
            label = 1 if all_prices[i] > all_prices[i-1] else 0
            X.append(feat)
            y.append(label)

        if len(X) < 50:
            return False

        n_features = len(X[0])
        self.weights = [0.0] * n_features
        self.bias = 0.0
        lr = 0.01
        epochs = 50

        for epoch in range(epochs):
            for xi, yi in zip(X, y):
                z = self.bias + sum(w * x for w, x in zip(self.weights, xi))
                pred = self._sigmoid(z)
                error = pred - yi
                for j in range(n_features):
                    self.weights[j] -= lr * error * xi[j]
                self.bias -= lr * error

        correct = 0
        for xi, yi in zip(X, y):
            z = self.bias + sum(w * x for w, x in zip(self.weights, xi))
            pred = 1.0 if self._sigmoid(z) >= 0.5 else 0.0
            if pred == yi:
                correct += 1
        self.accuracy = correct / len(X)
        self.train_sample_count = len(X)
        self.is_trained = True
        return True

    def predict(self, price_history):
        if not self.is_trained or self.weights is None:
            return None, 0.0
        feat = self._extract_features(price_history)
        if feat is None:
            return None, 0.0
        z = self.bias + sum(w * x for w, x in zip(self.weights, feat))
        prob = self._sigmoid(z)
        direction = 'buy' if prob >= 0.5 else 'sell'
        confidence = abs(prob - 0.5) * 2
        return direction, confidence


class WinRateTracker:
    """
    Tracks recent trade outcomes and dynamically adjusts TP/SL ratios.
    When win rate is high, expands TP; when low, tightens SL.
    """

    def __init__(self, window=20, base_tp=50, base_sl=50):
        self.window = window
        self.base_tp = base_tp
        self.base_sl = base_sl
        self.results = deque(maxlen=window)

    def record(self, is_win, pnl_points=0):
        self.results.append({'win': is_win, 'pnl': pnl_points})

    @property
    def win_rate(self):
        if not self.results:
            return 0.5
        wins = sum(1 for r in self.results if r['win'])
        return wins / len(self.results)

    @property
    def avg_win(self):
        wins = [r['pnl'] for r in self.results if r['win'] and r['pnl'] > 0]
        return sum(wins) / len(wins) if wins else 0

    @property
    def avg_loss(self):
        losses = [r['pnl'] for r in self.results if not r['win'] and r['pnl'] < 0]
        return sum(losses) / len(losses) if losses else 0

    def get_adjusted_tp_sl(self, base_tp, base_sl):
        if len(self.results) < 5:
            return base_tp, base_sl
        wr = self.win_rate
        if wr >= 0.6:
            adjusted_tp = int(base_tp * 1.2)
            adjusted_sl = base_sl
        elif wr >= 0.5:
            adjusted_tp = int(base_tp * 1.1)
            adjusted_sl = base_sl
        elif wr <= 0.35:
            adjusted_tp = max(30, int(base_tp * 0.8))
            adjusted_sl = max(30, int(base_sl * 0.9))
        else:
            adjusted_tp = base_tp
            adjusted_sl = base_sl
        return adjusted_tp, adjusted_sl

    def get_stats(self):
        return {
            'win_rate': f"{self.win_rate*100:.0f}%",
            'sample_count': len(self.results),
            'avg_win': f"{self.avg_win:.0f}",
            'avg_loss': f"{self.avg_loss:.0f}",
            'base_tp': self.base_tp,
            'base_sl': self.base_sl,
        }


class EnhancedMSE:
    """
    Enhanced MSE wrapper that adds multi-timeframe + ML signals
    on top of the existing MultiSignalEngine, without modifying it.
    """

    def __init__(self, working_dir=None):
        self.mtf = MultiTimeframeAnalyzer()
        self.ml = MLPredictor(working_dir=working_dir)
        self.win_tracker = WinRateTracker()
        self.enhanced_enabled = True
        self.mtf_signal = None
        self.mtf_confidence = 0.0
        self.ml_signal = None
        self.ml_confidence = 0.0
        self.combined_signal = None
        self.combined_confidence = 0.0
        self.combined_source = ""

    def train_ml(self):
        return self.ml.train_from_csv()

    def record_tick(self, price, timestamp=None):
        self.mtf.record(price, timestamp)

    def scan(self, price, sess_data, base_mse_signal, base_mse_conf, base_mse_source):
        """
        Scan for enhanced signals. Does NOT modify base MSE.
        Returns the best combined signal (enhanced or base).
        """
        self.mtf.scan()
        mtf_dir, mtf_score, mtf_details = self.mtf.get_signal()
        self.mtf_signal = mtf_dir
        self.mtf_confidence = mtf_score

        if self.ml.is_trained:
            ml_dir, ml_conf = self.ml.predict(list(self.mtf.price_history))
            self.ml_signal = ml_dir
            self.ml_confidence = ml_conf
        else:
            self.ml_signal = None
            self.ml_confidence = 0.0

        if not self.enhanced_enabled:
            self.combined_signal = base_mse_signal
            self.combined_confidence = base_mse_conf
            self.combined_source = base_mse_source
            return

        candidates = []
        if base_mse_signal:
            candidates.append((base_mse_signal, base_mse_conf, base_mse_source))
        if mtf_dir and mtf_score > 0.3:
            tp_pts = max(30, int(sess_data.get('high', price) - sess_data.get('low', price)) * 0.3) if sess_data else 50
            sl_pts = max(30, int(tp_pts * 0.6))
            candidates.append((mtf_dir, mtf_score, f'多框架對齊({mtf_score:.2f})'))
        if self.ml_signal and self.ml_confidence > 0.50:
            candidates.append((self.ml_signal, self.ml_confidence, f'ML預測({self.ml_confidence:.2f})'))

        agree_buy = sum(1 for c in candidates if c[0] == 'buy')
        agree_sell = sum(1 for c in candidates if c[0] == 'sell')

        if agree_buy >= 2 and (agree_buy > agree_sell):
            avg_conf = sum(c[1] for c in candidates if c[0] == 'buy') / agree_buy
            sources = [c[2] for c in candidates if c[0] == 'buy']
            self.combined_signal = 'buy'
            self.combined_confidence = min(avg_conf * 1.1, 1.0)
            self.combined_source = ' + '.join(sources)
        elif agree_sell >= 2 and (agree_sell > agree_buy):
            avg_conf = sum(c[1] for c in candidates if c[0] == 'sell') / agree_sell
            sources = [c[2] for c in candidates if c[0] == 'sell']
            self.combined_signal = 'sell'
            self.combined_confidence = min(avg_conf * 1.1, 1.0)
            self.combined_source = ' + '.join(sources)
        else:
            self.combined_signal = None
            self.combined_confidence = 0.0
            self.combined_source = ""

    def get_dynamic_tp_sl(self, base_tp, base_sl):
        return self.win_tracker.get_adjusted_tp_sl(base_tp, base_sl)

    def record_trade_result(self, is_win, pnl_points=0):
        self.win_tracker.record(is_win, pnl_points)

    def get_status(self):
        return {
            'mtf_signal': self.mtf_signal,
            'mtf_confidence': round(self.mtf_confidence, 2),
            'mtf_details': self.mtf.signals,
            'ml_signal': self.ml_signal,
            'ml_confidence': round(self.ml_confidence, 2),
            'ml_trained': self.ml.is_trained,
            'ml_accuracy': f"{self.ml.accuracy*100:.0f}%" if self.ml.is_trained else '--',
            'ml_samples': self.ml.train_sample_count,
            'combined_signal': self.combined_signal,
            'combined_confidence': round(self.combined_confidence, 2),
            'combined_source': self.combined_source,
            'win_rate': self.win_tracker.get_stats(),
            'enhanced_enabled': self.enhanced_enabled,
        }
