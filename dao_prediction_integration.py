#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
跨世代预测系统 - 整合到现有交易系统
将易经·物理·新闻分析整合到人手 AI 系统中
"""

import os
import sys
import csv
import glob

# 添加当前目录到路径（因为 dao_prediction 已经复制到 hsi_web 目录）
current_dir = os.path.dirname(os.path.abspath(__file__))
dao_path = os.path.join(current_dir, 'dao_prediction')
if dao_path not in sys.path:
    sys.path.insert(0, dao_path)

from nextgen_predictor import NextGenPredictor
from datetime import datetime
import json

class DaoPredictionIntegration:
    """
    道·预测整合模块
    
    功能：
    1. 在每次价格更新时，自动进行跨世代分析
    2. 将分析结果添加到交易系统的状态中
    3. 提供交易建议（不执行，只显示）
    4. 记录预测历史，用于学习和优化
    """
    
    def __init__(self, trading_core):
        """
        初始化
        
        参数:
            trading_core: 现有交易系统的 TradingCore 实例
        """
        self.trading_core = trading_core
        self.predictor = NextGenPredictor("跨世代分析器")
        self.predictor.trading_core = trading_core
        
        # 分析结果缓存
        self.last_analysis = None
        self.last_news = None
        self.analysis_count = 0
        
        # 启用状态
        self.enabled = True
        self.show_on_ui = True  # 是否在界面上显示
        
        # 历史日波幅快取（避免每次读 CSV）
        self._daily_range_cache = None
        self._daily_range_cache_date = None
        
        print("✅ 道·预测整合模块已初始化")
    
    def _get_historical_daily_range_stats(self):
        """
        从 market_data/ 目录读取历史每日 CSV，计算真实日波幅统计
        
        每日波幅 = high - low（从 CSV 的累计 high/low 取值）
        
        返回:
            dict: {'avg_10': float, 'avg_20': float, 'min': float, 'count': int}
        """
        today = datetime.now().date()
        # 每天只读一次
        if self._daily_range_cache and self._daily_range_cache_date == today:
            return self._daily_range_cache
        
        data_dir = os.path.join(self.trading_core.working_dir, 'market_data')
        files = sorted(glob.glob(os.path.join(data_dir, '*.csv')))
        
        daily_ranges = []
        for f in files[-30:]:  # 最近 30 个文件
            try:
                with open(f, 'r', encoding='utf-8') as fh:
                    reader = csv.DictReader(fh)
                    rows = list(reader)
                    if rows:
                        # CSV 每行的 high/low 是当日累计值，取最后一行
                        last = rows[-1]
                        high = float(last.get('high', 0) or 0)
                        low = float(last.get('low', 0) or 0)
                        if high > 0 and low > 0 and high > low:
                            daily_ranges.append(high - low)
            except Exception:
                continue
        
        if not daily_ranges:
            # 无历史数据时，用恒指期货经验默认值
            stats = {'avg_10': 220, 'avg_20': 220, 'min': 150, 'count': 0}
        else:
            avg_10 = sum(daily_ranges[-10:]) / min(len(daily_ranges), 10)
            avg_20 = sum(daily_ranges[-20:]) / min(len(daily_ranges), 20)
            stats = {
                'avg_10': round(avg_10, 1),
                'avg_20': round(avg_20, 1),
                'min': round(min(daily_ranges), 1),
                'count': len(daily_ranges)
            }
        
        self._daily_range_cache = stats
        self._daily_range_cache_date = today
        return stats
    
    def on_price_update(self, price, volume):
        """
        价格更新时的回调
        
        在每次价格更新时自动调用，进行分析
        """
        if not self.enabled:
            return None
        
        try:
            # 获取新闻
            news = self._get_news()

            # 获取真实市场上下文
            try:
                data = self.trading_core.data_engine.latest_data
                real_volume = data.get('volume', volume)
                open_price = data.get('open')
                prev_close = None
                if open_price:
                    prev_close = open_price - data.get('change', 0)
            except Exception:
                real_volume = volume
                open_price = None
                prev_close = None

            us_snapshot = {}
            try:
                us_snapshot = self.trading_core.us_market.get_snapshot() or {}
            except Exception:
                pass
            
            # 获取真实历史日波幅统计（从 market_data CSV 计算）
            daily_range_stats = self._get_historical_daily_range_stats()
            
            # 进行分析
            result = self.predictor.analyze_with_context(
                price=price,
                volume=real_volume,
                news=news,
                timestamp=datetime.now(),
                us_market=us_snapshot,
                open_price=open_price,
                prev_close=prev_close,
                daily_range_stats=daily_range_stats
            )
            
            # 缓存结果
            self.last_analysis = result
            self.last_news = news
            self.analysis_count += 1
            
            # 每10次分析打印一次
            if self.analysis_count % 10 == 0:
                print(f"📊 道·预测已完成 {self.analysis_count} 次分析")
                if result['iching']:
                    print(f"   最新卦象: {result['iching']['name']}")
                print(f"   建议: {result['recommendation']['action']}")
                print(f"   概率: {result['probability']:.2%}")
            
            return result
            
        except Exception as e:
            print(f"❌ 道·预测分析失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _get_news(self):
        """
        获取新闻（中文财经媒体：ETtoday、经济日报、明报）
        全部改為中文顯示
        """
        feeds = [
            'https://www.ettoday.net/rss/business.xml',
            'https://news.google.com/rss/search?q=%E6%81%92%E6%8C%87%E6%8C%87%E6%95%B8&hl=zh-TW&gl=TW&ceid=TW:zh-Hant',
            'https://news.google.com/rss/search?q=%E9%A6%99%E6%B8%AF%E8%82%A1%E5%B8%82&hl=zh-HK&gl=HK&ceid=HK:zh-Hant',
        ]
        try:
            import urllib.request
            import urllib.parse, xml.etree.ElementTree as ET, re
            titles = []
            for url in feeds:
                try:
                    req = urllib.request.Request(url, headers={
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    })
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        data = resp.read().decode('utf-8', errors='ignore')
                    root = ET.fromstring(data)
                    for item in root.findall('.//item')[:8]:
                        title = (item.findtext('title') or '').strip()
                        pub = (item.findtext('pubDate') or '').strip()
                        source = (item.findtext('source') or '').strip()
                        if title:
                            titles.append({'title': title, 'source': source, 'date': pub})
                except Exception:
                    continue
                if len(titles) >= 6:
                    break
            if titles:
                return titles[:6]
        except Exception:
            pass
        return None
    
    def get_analysis_for_ui(self):
        """
        获取用于界面显示的分析结果
        
        返回:
            dict: 格式化的分析结果（即使无分析结果也返回统计数据）
        """
        if not self.show_on_ui:
            return None
        
        # 历史日波幅统计（始终可计算，不依赖 last_analysis）
        daily_stats = self._get_historical_daily_range_stats()
        
        # 预测准确率统计（始终可计算）
        acc = self.predictor.accuracy_stats
        accuracy_rate = round(acc['correct'] / acc['total'] * 100, 1) if acc.get('total', 0) > 0 else 0.0
        
        # 基本統計結構（即使無分析結果也返回）
        base_stats = {
            'enabled': self.enabled,
            'daily_range_stats': daily_stats,
            'accuracy_stats': {
                'total': acc.get('total', 0),
                'correct': acc.get('correct', 0),
                'accuracy': accuracy_rate
            },
            'prediction_history_count': len(self.predictor.prediction_history),
            'analysis_count': self.analysis_count,
        }
        
        if not self.last_analysis:
            return base_stats
        
        result = self.last_analysis
        
        # 安全地获取值
        iching = result.get('iching', {})
        physics = result.get('physics', {})
        recommendation = result.get('recommendation', {})
        market_context = result.get('market_context', {})
        news_analysis = result.get('news_analysis', {})
        volatility_range = physics.get('volatility_range', {})
        
        range_direction = result.get('range_direction', {})
        range_prediction = result.get('range_prediction', {})
        
        base_stats.update({
            'hexagram': {
                'symbol': iching.get('symbol', '䷄'),
                'name': iching.get('name', '未知'),
                'meaning': iching.get('meaning', '')
            },
            'physics': {
                'entropy': physics.get('entropy', 0.5),
                'phase': physics.get('phase', {}).get('phase', 'neutral'),
                'yang_ratio': physics.get('yang_ratio', 0.5),
                'volatility_range': volatility_range
            },
            'market_context': market_context,
            'news_analysis': news_analysis,
            'range_direction': range_direction,
            'range_prediction': range_prediction,
            'recommendation': {
                'action': recommendation.get('action', 'wait'),
                'suggestion': recommendation.get('suggestion', ''),
                'probability': recommendation.get('probability', 0.5),
                'risk_level': recommendation.get('risk_level', 'high')
            },
            'probability': result.get('probability', 0.5),
            'news_items': self.last_news or []
        })
        
        return base_stats
    
    def toggle(self):
        """切换启用状态"""
        self.enabled = not self.enabled
        status = "启用" if self.enabled else "禁用"
        print(f"🎛️ 道·预测系统已{status}")
        return self.enabled

# 测试代码
if __name__ == "__main__":
    # 测试导入
    print("✅ DaoPredictionIntegration 模块加载成功")
