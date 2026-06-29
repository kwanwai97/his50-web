"""
演示程序 - 展示道·预测系统如何工作
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from analyzer import DaoPredictor
import random
from datetime import datetime, timedelta

def generate_mock_data(n=100):
    """
    生成模拟的价格和成交量数据
    """
    base_price = 23000
    data = []
    
    price = base_price
    for i in range(n):
        # 模拟价格变化
        change = random.uniform(-50, 50)
        price += change
        
        # 模拟成交量
        volume = random.uniform(100, 1000)
        
        # 时间戳
        timestamp = datetime.now() - timedelta(minutes=n-i)
        
        data.append({
            'price': price,
            'volume': volume,
            'timestamp': timestamp
        })
    
    return data

def main():
    """主演示程序"""
    print("🌟 道·预测系统 - 演示")
    print("=" * 50)
    print()
    
    # 创建预测器
    predictor = DaoPredictor("道·预测 v1.0")
    
    # 生成模拟数据
    print("📊 正在生成模拟数据...")
    mock_data = generate_mock_data(50)
    print(f"✅ 已生成 {len(mock_data)} 条数据")
    print()
    
    # 分析最新数据
    print("🔮 开始分析...")
    latest_data = mock_data[-1]
    
    result = predictor.analyze(
        price=latest_data['price'],
        volume=latest_data['volume'],
        timestamp=latest_data['timestamp']
    )
    
    # 显示分析结果
    summary = predictor.get_analysis_summary(result)
    print(summary)
    
    # 保存结果
    output_file = "analysis_result.json"
    predictor.save_analysis(output_file)
    print(f"✅ 分析结果已保存到: {output_file}")
    print()
    
    # 显示历史统计
    print("📈 历史统计:")
    print(f"  - 总分析次数: {len(predictor.analysis_history)}")
    print()
    
    print("=" * 50)
    print("演示完成！")
    print()
    print("💡 提示:")
    print("  1. 这个系统目前使用模拟数据")
    print("  2. 要连接真实数据，请修改 generate_mock_data()")
    print("  3. 系统会自动保存分析历史")
    print("  4. 可以基于历史数据优化预测")

if __name__ == "__main__":
    main()
