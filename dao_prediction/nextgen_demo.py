"""
演示：跨世代预测系统
展示如何结合新闻、易经、物理进行预测
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from nextgen_predictor import NextGenPredictor
from datetime import datetime
import json

def generate_mock_news():
    """生成模拟新闻"""
    news_templates = [
        {'title': '美联储宣布维持利率不变', 'sentiment': 0.3, 'impact': 'medium'},
        {'title': '中美贸易谈判取得进展', 'sentiment': 0.6, 'impact': 'high'},
        {'title': '地缘政治冲突升级', 'sentiment': -0.7, 'impact': 'high'},
        {'title': '经济数据显示通胀放缓', 'sentiment': 0.4, 'impact': 'medium'},
        {'title': '科技股财报超预期', 'sentiment': 0.5, 'impact': 'medium'}
    ]
    
    # 随机选1-3条新闻
    import random
    n = random.randint(1, 3)
    return random.sample(news_templates, n)

def main():
    """主演示程序"""
    print("🌟" * 20)
    print("跨世代预测系统 - 演示")
    print("融合：易经 + 物理 + 新闻 + 机器学习")
    print("🌟" * 20)
    print()
    
    # 创建预测器
    predictor = NextGenPredictor()
    
    # 模拟几次预测
    print("📊 进行模拟预测...")
    print()
    
    test_cases = [
        {'price': 23100, 'volume': 800, 'has_news': True},
        {'price': 23050, 'volume': 600, 'has_news': False},
        {'price': 23200, 'volume': 1200, 'has_news': True},
    ]
    
    for i, case in enumerate(test_cases, 1):
        print(f"🔮 预测 #{i}")
        print("-" * 50)
        
        # 生成新闻（如果需要）
        news = generate_mock_news() if case['has_news'] else None
        
        # 进行分析
        result = predictor.analyze_with_context(
            price=case['price'],
            volume=case['volume'],
            news=news,
            timestamp=datetime.now()
        )
        
        # 显示结果
        print(f"价格: {case['price']}")
        print(f"成交量: {case['volume']}")
        
        if news:
            print(f"新闻数量: {len(news)}")
            for n in news:
                print(f"  - {n['title']} (情绪: {n['sentiment']})")
        
        print()
        print(f"☯ 卦象: {result['iching']['symbol']} {result['iching']['name']}")
        print(f"💡 建议: {result['recommendation']['action']}")
        print(f"🎯 概率: {result['probability']:.2%}")
        
        if result.get('news_analysis'):
            print(f"📰 新闻影响: {result['news_analysis']['impact_level']}")
            print(f"   预测市场反应: {result['news_analysis']['predicted_market_reaction']}")
        
        if result.get('learning_opportunity'):
            print(f"📚 学习机会: {len(result['learning_opportunity']['learning_points'])} 个要点")
        
        print()
        
        # 模拟记录实际结果（用于学习）
        import random
        actual = {
            'direction': random.choice(['up', 'down', 'neutral']),
            'profit': random.uniform(-100, 100)
        }
        
        is_correct = predictor.record_actual_result(result, actual)
        print(f"✅ 已记录实际结果: {actual['direction']} (预测{'正确' if is_correct else '错误'})")
        print()
    
    # 显示学习报告
    print("=" * 50)
    print(predictor.get_learning_report())
    print()
    
    # 优化建议
    print("💡 优化建议:")
    suggestions = predictor.optimize_from_learning()
    for s in suggestions:
        print(f"  - {s}")
    print()
    
    # 保存系统
    predictor.save_system()
    print("✅ 系统状态已保存")
    print()
    
    print("=" * 50)
    print("演示完成！")
    print()
    print("🚀 下一步:")
    print("  1. 连接真实新闻API")
    print("  2. 整合到现有交易系统")
    print("  3. 持续收集预测结果，优化准确率")
    print("  4. 添加更多数据源（社交媒体、财报等）")

if __name__ == "__main__":
    main()
