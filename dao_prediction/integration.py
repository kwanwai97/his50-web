"""
跨世代预测系统 - 用于整合到现有交易系统
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from nextgen_predictor import NextGenPredictor

class CrossGenerationAnalyzer:
    """
    跨世代分析器
    
    可以无缝整合到现有交易系统中
    提供：
    1. 易经卦象预测
    2. 物理特性分析
    3. 新闻情绪分析
    4. 学习优化
    """
    
    def __init__(self):
        self.predictor = NextGenPredictor("跨世代分析器")
        self.enabled = True
        
    def analyze_market(self, price, volume, news=None):
        """
        分析市场（供外部调用）
        
        参数:
            price: 当前价格
            volume: 成交量
            news: 新闻列表（可选）
        
        返回:
            dict: {
                'signal': 'buy'/'sell'/'wait',
                'confidence': float,  # 0-1
                'hexagram': str,       # 卦象名称
                'reason': str,         # 原因说明
                'learning': dict       # 学习机会
            }
        """
        if not self.enabled:
            return None
        
        try:
            # 进行分析
            result = self.predictor.analyze_with_context(price, volume, news)
            
            # 转换为简化格式
            signal = result['recommendation']['action']
            confidence = result['probability']
            hexagram = result['iching']['name'] if result['iching'] else '未知'
            
            reason = f"{hexagram}: {result['iching']['meaning'] if result['iching'] else ''}"
            
            if result.get('news_analysis'):
                reason += f"\n新闻影响: {result['news_analysis']['impact_level']}"
            
            return {
                'signal': signal,
                'confidence': confidence,
                'hexagram': hexagram,
                'reason': reason,
                'full_result': result  # 完整结果
            }
        
        except Exception as e:
            print(f"❌ 分析失败: {e}")
            return None
    
    def record_outcome(self, analysis_result, actual_direction, profit):
        """
        记录实际结果（用于学习）
        
        参数:
            analysis_result: 之前的分析结果
            actual_direction: 实际方向 ('up'/'down'/'neutral')
            profit: 实际盈亏
        """
        if not analysis_result or 'full_result' not in analysis_result:
            return
        
        outcome = {
            'direction': actual_direction,
            'profit': profit
        }
        
        self.predictor.record_actual_result(analysis_result['full_result'], outcome)
    
    def get_stats(self):
        """获取统计信息"""
        return self.predictor.get_learning_report()
    
    def enable(self):
        """启用分析器"""
        self.enabled = True
    
    def disable(self):
        """禁用分析器"""
        self.enabled = False

# 单例模式
_analyzer_instance = None

def get_analyzer():
    """获取分析器单例"""
    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = CrossGenerationAnalyzer()
    return _analyzer_instance

if __name__ == "__main__":
    # 测试
    analyzer = get_analyzer()
    
    # 模拟分析
    result = analyzer.analyze_market(23000, 500)
    print("分析结果:")
    print(f"  信号: {result['signal']}")
    print(f"  置信度: {result['confidence']:.2%}")
    print(f"  卦象: {result['hexagram']}")
    print(f"  原因: {result['reason']}")
