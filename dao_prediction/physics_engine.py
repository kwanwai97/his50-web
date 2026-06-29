"""
物理引擎 - 用物理定律分析市场
灵感来自：统计力学、流体力学、熵增定律
"""

import numpy as np
from collections import deque

class MarketPhysics:
    """
    市场物理引擎
    将市场视为一个物理系统进行分析
    """
    
    def __init__(self, window_size=100):
        self.window_size = window_size
        self.price_history = deque(maxlen=window_size)
        self.volume_history = deque(maxlen=window_size)
        
    def add_data(self, price, volume):
        """添加新的价格和成交量数据"""
        self.price_history.append(price)
        self.volume_history.append(volume)
    
    def calculate_entropy(self, prices=None):
        """
        计算市场熵（混乱度）
        熵越高 = 市场越混乱 = 越难预测
        
        返回:
            float: 熵值 (0-1)
        """
        if prices is None:
            prices = list(self.price_history)
        
        if len(prices) < 10:
            return 0.5
        
        # 将价格变化离散化为状态
        changes = np.diff(prices)
        states = ['up' if c > 0 else 'down' if c < 0 else 'flat' for c in changes]
        
        # 计算概率分布
        unique, counts = np.unique(states, return_counts=True)
        probabilities = counts / len(states)
        
        # 计算香农熵
        entropy = -np.sum(probabilities * np.log2(probabilities + 1e-10))
        
        # 归一化到 0-1
        max_entropy = np.log2(3)  # 3种状态的最大熵
        normalized_entropy = entropy / max_entropy
        
        return normalized_entropy
    
    def detect_phase_transition(self, prices=None):
        """
        检测相变（趋势转换点）
        像水变成冰一样，市场也会突然转换状态
        
        返回:
            dict: {
                'phase': 'bull'/'bear'/'transition'/'neutral',
                'strength': float,  # 相变强度
                'confidence': float  # 置信度
            }
        """
        if prices is None:
            prices = list(self.price_history)
        
        if len(prices) < 20:
            # 数据不足时，基于现有数据给出初步判断
            if len(prices) < 2:
                return {'phase': 'neutral', 'strength': 0, 'confidence': 0.3}
            
            # 简单判断：看最近的价格变化
            recent_change = (prices[-1] - prices[0]) / prices[0]
            
            if recent_change > 0.001:
                phase = 'bull'
            elif recent_change < -0.001:
                phase = 'bear'
            else:
                phase = 'neutral'
            
            return {
                'phase': phase,
                'strength': min(abs(recent_change) * 10, 1.0),
                'confidence': 0.3  # 数据不足，置信度低
            }
        
        # 计算短期和长期趋势
        short_ma = np.mean(prices[-5:])
        long_ma = np.mean(prices[-20:])
        
        # 计算波动率
        volatility = np.std(prices[-10:])
        
        # 判断相变
        if short_ma > long_ma * 1.02:
            phase = 'bull'
            strength = (short_ma - long_ma) / long_ma
        elif short_ma < long_ma * 0.98:
            phase = 'bear'
            strength = (long_ma - short_ma) / long_ma
        else:
            phase = 'transition'
            strength = abs(short_ma - long_ma) / long_ma
        
        # 计算置信度（基于波动率，波动率越低置信度越高）
        mean_price = np.mean(prices)
        if mean_price > 0:
            confidence = 1.0 / (1.0 + volatility / mean_price)
        else:
            confidence = 0.5
        
        return {
            'phase': phase,
            'strength': min(strength, 1.0),
            'confidence': min(confidence, 1.0)
        }
    
    def calculate_momentum_field(self, prices=None, volumes=None):
        """
        计算动量场（像磁场一样）
        显示市场的"力量"方向和强度
        
        返回:
            dict: {
                'direction': float,  # -1 到 1
                'strength': float,   # 0 到 1
                'field_lines': list  # 场线（用于可视化）
            }
        """
        if prices is None:
            prices = list(self.price_history)
        if volumes is None:
            volumes = list(self.volume_history)
        
        if len(prices) < 10:
            return {'direction': 0, 'strength': 0, 'field_lines': []}
        
        # 计算价格和成交量的加权动量
        price_changes = np.diff(prices)
        if len(price_changes) > 0 and len(volumes) > 1:
            weighted_momentum = np.sum(price_changes[-5:] * np.array(volumes[-6:-1]))
        else:
            weighted_momentum = np.sum(price_changes[-5:]) if len(price_changes) > 0 else 0
        
        # 归一化
        max_possible = np.max(prices) - np.min(prices) if len(prices) > 0 else 1
        if max_possible == 0:
            max_possible = 1
        
        direction = np.sign(weighted_momentum)
        strength = min(abs(weighted_momentum) / (max_possible * 100), 1.0)
        
        return {
            'direction': direction,
            'strength': strength,
            'field_lines': []  # 暂时不实现可视化
        }
    
    def calculate_yang_ratio(self, prices=None):
        """
        计算阳爻比例（用于易经映射）
        阳 = 上涨动能
        
        返回:
            float: 阳爻比例 (0-1)
        """
        if prices is None:
            prices = list(self.price_history)
        
        if len(prices) < 2:
            return 0.5
        
        # 统计上涨的K线数量
        up_count = 0
        total_count = len(prices) - 1
        
        for i in range(1, len(prices)):
            if prices[i] > prices[i-1]:
                up_count += 1
        
        return up_count / total_count if total_count > 0 else 0.5
    

    def get_range_stats(self, prices=None):
        """
        计算近期波幅统计（10/20 根价格序列）
        """
        if prices is None:
            prices = list(self.price_history)
        if len(prices) < 5:
            return {'avg_20': 0, 'avg_10': 0, 'overnight_change': 0}
        w20 = prices[-20:]
        w10 = prices[-10:]
        def _rng(arr):
            return abs(arr[-1] - arr[0]) if arr else 0
        avg_20 = _rng(w20)
        avg_10 = _rng(w10)
        overnight_change = (prices[-1] - prices[0]) if len(prices) > 1 else 0
        return {'avg_20': avg_20, 'avg_10': avg_10, 'overnight_change': overnight_change}

    def get_market_state(self):
        """
        获取完整的市场物理状态
        
        返回:
            dict: 市场状态
        """
        prices = list(self.price_history)
        volumes = list(self.volume_history)
        
        rs = self.get_range_stats(prices)
        return {
            'entropy': self.calculate_entropy(prices),
            'phase': self.detect_phase_transition(prices),
            'momentum': self.calculate_momentum_field(prices, volumes),
            'yang_ratio': self.calculate_yang_ratio(prices),
            'trend_strength': self.calculate_trend_strength(prices),
            'volatility': self.calculate_volatility(prices),
            'volatility_range': self.predict_range(prices[-1] if prices else 0),
            'avg_range_20': rs['avg_20'],
            'avg_range_10': rs['avg_10'],
            'overnight_change': rs['overnight_change']
        }
    
    def calculate_trend_strength(self, prices=None):
        """计算趋势强度 (-1 到 1)"""
        if prices is None:
            prices = list(self.price_history)
        
        if len(prices) < 10:
            return 0
        
        # 使用线性回归的斜率
        x = np.arange(len(prices[-10:]))
        y = prices[-10:]
        slope = np.polyfit(x, y, 1)[0]
        
        # 归一化
        max_price = np.max(prices)
        normalized_slope = slope / max_price if max_price > 0 else 0
        
        return np.clip(normalized_slope * 1000, -1, 1)
    
    def calculate_volatility(self, prices=None):
        """计算波动率"""
        if prices is None:
            prices = list(self.price_history)
        
        if len(prices) < 2:
            return 0
        
        returns = np.diff(prices) / prices[:-1]
        return np.std(returns)

    def predict_range(self, price, window=20):
        """
        预测今日波幅区间（基于历史波动率）

        返回:
            dict: {'low': float, 'high': float, 'volatility': float, 'confidence': float}
        """
        prices = list(self.price_history) if self.price_history else [price]
        prices = prices[-window:]
        if len(prices) < 2:
            base = price * 0.01
            return {'low': price - base, 'high': price + base, 'volatility': 0.0, 'confidence': 0.3}

        returns = np.diff(prices) / prices[:-1]
        vol = np.std(returns)
        # 年化到日波动率（按约240分钟估算）
        daily_vol = vol * np.sqrt(240)
        if daily_vol <= 0:
            daily_vol = 0.005

        confidence = min(1.0, len(prices) / window)
        band = price * daily_vol
        return {
            'low': round(price - band, 2),
            'high': round(price + band, 2),
            'volatility': round(float(daily_vol), 6),
            'confidence': round(float(confidence), 3)
        }
