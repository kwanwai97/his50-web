"""
主分析器 - 整合所有模块，提供完整分析
"""

import json
from datetime import datetime
from iching_mapper import IChingMapper
from physics_engine import MarketPhysics
from feature_space import FeatureSpace

class DaoPredictor:
    """
    道·预测系统主分析器
    
    整合：
    1. 物理引擎 - 分析市场物理特性
    2. 易经映射 - 映射到卦象
    3. 特征空间 - 提取多维特征
    """
    
    def __init__(self, name="DaoPredictor"):
        self.name = name
        self.physics = MarketPhysics()
        self.iching = IChingMapper()
        self.feature_space = FeatureSpace()
        
        self.analysis_history = []
        
    def analyze(self, price, volume, timestamp=None):
        """
        完整分析：输入价格/成交量，输出卦象+建议+概率
        
        参数:
            price: 当前价格
            volume: 成交量
            timestamp: 时间戳（可选）
        
        返回:
            dict: 完整分析结果
        """
        # 1. 添加数据到物理引擎
        self.physics.add_data(price, volume)
        
        # 2. 获取市场物理状态
        market_state = self.physics.get_market_state()
        
        # 3. 提取多维特征
        features = self.feature_space.extract_features(price, volume, timestamp)
        
        # 4. 映射到易经卦象
        hexagram = self.iching.map_to_hexagram(market_state)
        
        # 5. 获取交易建议
        recommendation = self.iching.get_trade_recommendation(hexagram)
        
        # 6. 整合结果
        result = {
            'timestamp': timestamp or datetime.now().isoformat(),
            'price': price,
            'volume': volume,
            
            # 物理分析
            'physics': {
                'entropy': market_state['entropy'],
                'phase': market_state['phase'],
                'momentum': market_state['momentum'],
                'yang_ratio': market_state['yang_ratio'],
                'volatility_range': market_state.get('volatility_range', {}),
                'avg_range_20': market_state.get('avg_range_20'),
                'avg_range_10': market_state.get('avg_range_10'),
                'overnight_change': market_state.get('overnight_change'),
                'trend_strength': market_state.get('trend_strength'),
            },
            
            # 易经分析
            'iching': hexagram,
            
            # 交易建议
            'recommendation': recommendation,
            
            # 多维特征
            'features': features,
            
            # 综合概率
            'probability': self._calculate_comprehensive_probability(
                market_state, hexagram, recommendation
            )
        }
        
        # 保存到历史
        self.analysis_history.append(result)
        
        return result
    
    def _calculate_comprehensive_probability(self, market_state, hexagram, recommendation):
        """
        计算综合概率（结合物理+易经）
        改进版：更合理的权重分配
        """
        # 基础概率来自卦象
        base_prob = hexagram.get('probability', 0.5) if hexagram else 0.5
        
        # 物理状态的可信度
        entropy = market_state['entropy']
        phase = market_state['phase']
        
        # 熵因子：熵越低（越有序），概率越可靠
        # 但不过度惩罚
        entropy_factor = 0.7 + 0.3 * (1.0 - entropy)  # 0.7-1.0
        
        # 相变置信度
        phase_factor = 0.7 + 0.3 * phase.get('confidence', 0.5)  # 0.7-1.0
        
        # 阳爻比例与卦象的匹配度
        yang_ratio = market_state['yang_ratio']
        if hexagram:
            hexagram_yang = hexagram.get('yang_lines', 3) / 6
            yang_match = 1.0 - abs(yang_ratio - hexagram_yang)
        else:
            yang_match = 0.5
        
        yang_factor = 0.7 + 0.3 * yang_match  # 0.7-1.0
        
        # 综合概率（加权平均）
        comprehensive_prob = base_prob * entropy_factor * phase_factor * yang_factor
        
        # 限制范围
        return min(max(comprehensive_prob, 0.1), 0.95)
    
    def get_analysis_summary(self, result):
        """
        生成人类可读的分析摘要
        
        返回:
            str: 格式化的分析摘要
        """
        if not result:
            return "无分析结果"
        
        summary = []
        summary.append("=" * 50)
        summary.append(f"📊 {self.name} 分析报告")
        summary.append("=" * 50)
        summary.append(f"⏰ 时间: {result['timestamp']}")
        summary.append(f"💰 价格: {result['price']}")
        summary.append(f"📈 成交量: {result['volume']}")
        summary.append("")
        
        # 物理分析
        summary.append("🔬 物理分析:")
        summary.append(f"  - 市场熵: {result['physics']['entropy']:.2f} ({'混乱' if result['physics']['entropy'] > 0.5 else '有序'})")
        summary.append(f"  - 市场相: {result['physics']['phase']['phase']}")
        summary.append(f"  - 阳爻比例: {result['physics']['yang_ratio']:.2f}")
        summary.append("")
        
        # 易经分析
        if result['iching']:
            summary.append("☯ 易经分析:")
            summary.append(f"  - 卦象: {result['iching']['symbol']} {result['iching']['name']}")
            summary.append(f"  - 含义: {result['iching']['meaning']}")
            summary.append("")
        
        # 交易建议
        if result['recommendation']:
            summary.append("💡 交易建议:")
            summary.append(f"  - 动作: {result['recommendation']['action']}")
            summary.append(f"  - 建议: {result['recommendation']['suggestion']}")
            summary.append(f"  - 概率: {result['recommendation']['probability']:.2%}")
            summary.append(f"  - 风险: {result['recommendation']['risk_level']}")
            summary.append("")
        
        # 综合概率
        summary.append(f"🎯 综合预测概率: {result['probability']:.2%}")
        summary.append("=" * 50)
        
        return "\n".join(summary)
    
    def save_analysis(self, filepath):
        """保存分析结果到文件"""
        # 转换 datetime 为字符串
        def convert_datetime(obj):
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            elif hasattr(obj, 'isoformat'):  # datetime 对象
                return obj.isoformat()
            else:
                return obj
        
        converted_history = convert_datetime(self.analysis_history)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(converted_history, f, ensure_ascii=False, indent=2)
    
    def load_analysis(self, filepath):
        """从文件加载分析结果"""
        with open(filepath, 'r', encoding='utf-8') as f:
            self.analysis_history = json.load(f)
