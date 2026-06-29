"""
特征空间 - 提取多维度市场特征
将市场映射到高维特征空间
"""

import numpy as np
from datetime import datetime

class FeatureSpace:
    """
    多维特征空间
    提取市场的多维度特征
    """
    
    def __init__(self):
        self.features = {}
    
    def extract_features(self, price, volume, timestamp=None):
        """
        提取多维度特征
        
        参数:
            price: 当前价格
            volume: 成交量
            timestamp: 时间戳（可选）
        
        返回:
            dict: 多维度特征
        """
        features = {}
        
        # 1. 价格维度
        features.update(self._extract_price_features(price))
        
        # 2. 时间维度
        features.update(self._extract_time_features(timestamp))
        
        # 3. 波动维度
        features.update(self._extract_volatility_features(price))
        
        # 4. 成交维度
        features.update(self._extract_volume_features(volume))
        
        self.features = features
        return features
    
    def _extract_price_features(self, price):
        """提取价格相关特征"""
        # 这里需要历史数据，暂时返回基本特征
        return {
            'current_price': price,
            'price_level': self._categorize_price_level(price)
        }
    
    def _extract_time_features(self, timestamp):
        """提取时间相关特征"""
        if timestamp is None:
            timestamp = datetime.now()
        
        # 时辰（古代时辰）
        hour = timestamp.hour
        earthly_branch = self._get_earthly_branch(hour)
        
        # 星期
        weekday = timestamp.weekday()
        weekday_name = ['月', '火', '水', '木', '金', '土', '日'][weekday]
        
        return {
            'hour': hour,
            'earthly_branch': earthly_branch,
            'weekday': weekday_name,
            'is_morning': 5 <= hour <= 11,
            'is_afternoon': 12 <= hour <= 17,
            'is_night': 18 <= hour <= 23 or 0 <= hour <= 4
        }
    
    def _extract_volatility_features(self, price):
        """提取波动率相关特征"""
        # 暂时返回占位符
        return {
            'volatility_level': 'medium',  # low/medium/high
            'price_change': 0  # 需要历史数据
        }
    
    def _extract_volume_features(self, volume):
        """提取成交量相关特征"""
        return {
            'current_volume': volume,
            'volume_level': self._categorize_volume(volume)
        }
    
    def _categorize_price_level(self, price):
        """将价格分级（用于易经映射）"""
        # 简化版：根据价格位置判断
        return 'medium'
    
    def _categorize_volume(self, volume):
        """将成交量分级"""
        if volume > 1000:
            return 'high'
        elif volume > 500:
            return 'medium'
        else:
            return 'low'
    
    def _get_earthly_branch(self, hour):
        """
        获取时辰（地支）
        子时: 23:00-01:00
        丑时: 01:00-03:00
        ...
        """
        branches = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥']
        
        if hour == 23 or hour == 0:
            return '子'
        elif 1 <= hour <= 2:
            return '丑'
        elif 3 <= hour <= 4:
            return '寅'
        elif 5 <= hour <= 6:
            return '卯'
        elif 7 <= hour <= 8:
            return '辰'
        elif 9 <= hour <= 10:
            return '巳'
        elif 11 <= hour <= 12:
            return '午'
        elif 13 <= hour <= 14:
            return '未'
        elif 15 <= hour <= 16:
            return '申'
        elif 17 <= hour <= 18:
            return '酉'
        elif 19 <= hour <= 20:
            return '戌'
        elif 21 <= hour <= 22:
            return '亥'
        
        return '未知'
    
    def calculate_yang_ratio_from_features(self, features):
        """
        根据特征计算阳爻比例
        
        返回:
            float: 阳爻比例 (0-1)
        """
        score = 0.5  # 基础分数
        
        # 根据时间调整
        hour = features.get('hour', 12)
        if 9 <= hour <= 15:  # 上午到下午，阳气盛
            score += 0.1
        
        # 根据价格变化调整（需要历史数据）
        # 暂时省略
        
        return np.clip(score, 0, 1)
