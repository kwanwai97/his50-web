"""
道·预测系统 - 网页界面
"""

from flask import Flask, render_template, jsonify, request
import sys
import os
sys.path.append(os.path.dirname(__file__))

from analyzer import DaoPredictor
import random
from datetime import datetime

app = Flask(__name__)

# 创建预测器实例
predictor = DaoPredictor("道·预测 v1.0")

@app.route('/')
def index():
    """主页"""
    return render_template('dao_index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze():
    """API: 进行分析"""
    try:
        data = request.json
        price = float(data.get('price', 23000))
        volume = float(data.get('volume', 500))
        
        # 进行分析
        result = predictor.analyze(price, volume, datetime.now())
        
        return jsonify({
            'success': True,
            'result': result
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/api/history', methods=['GET'])
def get_history():
    """API: 获取分析历史"""
    return jsonify({
        'success': True,
        'history': predictor.analysis_history[-20:]  # 最近20条
    })

@app.route('/api/mock_analyze', methods=['POST'])
def mock_analyze():
    """API: 使用模拟数据进行分析"""
    # 生成随机价格
    base_price = 23000
    price = base_price + random.uniform(-200, 200)
    volume = random.uniform(100, 1000)
    
    # 进行分析
    result = predictor.analyze(price, volume, datetime.now())
    
    return jsonify({
        'success': True,
        'result': result
    })

if __name__ == '__main__':
    # 创建templates目录
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    print("🌟 道·预测系统启动中...")
    print("📱 访问网址: http://127.0.0.1:5001")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=5001, debug=True)
