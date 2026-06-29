"""
跨世代预测系统 - 整合版
融合物理·易经·新闻·多维分析
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from analyzer import DaoPredictor
import json
from datetime import datetime, timedelta
import random

class NextGenPredictor:
    """
    跨世代预测系统
    
    融合：
    1. 易经智慧（2000+年历史）
    2. 物理定律（熵、相变、动量场）
    3. 新闻情绪分析
    4. 多维特征空间
    5. 机器学习优化
    """
    
    def __init__(self, name="跨世代预测系统"):
        self.name = name
        self.dao_predictor = DaoPredictor(name)
        self.range_predictor = RangeDirectionPredictor()
        
        # 新闻数据库
        self.news_history = []
        
        # 预测历史（用于学习和优化）
        self.prediction_history = []
        
        # 准确率统计
        self.accuracy_stats = {
            'total': 0,
            'correct': 0,
            'by_hexagram': {}
        }
    
    def analyze_with_context(self, price, volume, news=None, timestamp=None, us_market=None, open_price=None, prev_close=None, daily_range_stats=None):
        """
        综合分析：结合价格、成交量、新闻、美股、开市价
        
        新增参数:
            us_market: dict from USMarketDataEngine.get_snapshot()
            open_price: 开市价
            prev_close: 昨日收市价
            daily_range_stats: dict {'avg_10': float, 'avg_20': float, 'min': float}
                               真实历史每日波幅统计，优先于 tick 级数据
        
        返回:
            dict: 完整的跨世代分析结果
        """
        # 1. 基础道·预测分析
        base_result = self.dao_predictor.analyze(price, volume, timestamp)
        
        # 2. 新闻情绪分析
        news_analysis = self._analyze_news(news) if news else None
        
        # 3. 整合新闻影响
        if news_analysis:
            base_result = self._integrate_news(base_result, news_analysis)
        
        # 4. 附加市场上下文（不影响概率，仅作记录/展示）
        base_result['market_context'] = {
            'open_price': open_price,
            'prev_close': prev_close,
            'us_market': us_market or {}
        }

        # 5. 新增：波幅 + 方向预测（真实数据驱动，降低随机性）
        try:
            # 优先使用真实历史日波幅（从 market_data CSV 计算），而非 tick 级首尾差
            if daily_range_stats:
                avg_20 = daily_range_stats.get('avg_20', 0) or 0
                avg_10 = daily_range_stats.get('avg_10', 0) or 0
                min_daily = daily_range_stats.get('min', 120)
            else:
                avg_20 = base_result.get('physics', {}).get('avg_range_20', 0) or 0
                avg_10 = base_result.get('physics', {}).get('avg_range_10', 0) or 0
                min_daily = 120
            open_price = open_price
            prev_close = prev_close
            overnight_change = base_result.get('physics', {}).get('overnight_change', 0)
            us_market_snapshot = us_market or {}
            us_bias = 'neutral'
            try:
                dj = float(us_market_snapshot.get('dji', {}).get('change_percent', 0))
            except Exception:
                dj = 0.0
            if dj < -0.5:
                us_bias = 'down'
            elif dj > 0.5:
                us_bias = 'up'
            range_pred = self.range_predictor.predict_range(
                open_price=open_price,
                prev_close=prev_close,
                avg_range_20=avg_20,
                avg_range_10=avg_10,
                overnight_change=overnight_change,
                us_bias=us_bias,
                min_floor=int(min_daily * 0.8),
            )
            iching_bias = 'neutral'
            if base_result.get('recommendation', {}).get('action') == 'buy':
                iching_bias = 'bullish'
            elif base_result.get('recommendation', {}).get('action') == 'sell':
                iching_bias = 'bearish'
            dir_pred = self.range_predictor.predict_direction(
                price=price,
                prev_close=prev_close,
                overnight_change=overnight_change,
                us_bias=us_bias,
                news_sentiment=base_result.get('news_analysis', {}).get('overall_sentiment'),
                iching_bias=iching_bias,
                volatility=base_result.get('physics', {}).get('volatility'),
            )
            base_result['range_direction'] = {
                'range': range_pred,
                'direction': dir_pred,
            }
            base_result['range_prediction'] = {
                'expected_range': range_pred.get('predicted_range'),
                'up_prob': dir_pred.get('up_prob'),
                'down_prob': dir_pred.get('down_prob'),
                'bias': dir_pred.get('bias'),
                'confidence': range_pred.get('confidence'),
            }
        except Exception as e:
            import traceback
            print('[RANGE PREDICT ERROR]', e)
            traceback.print_exc()

        # 6. 生成学习机会
        learning_opportunity = self._generate_learning_opportunity(base_result, news)
        base_result['learning_opportunity'] = learning_opportunity
        
        # 7. 保存到历史
        self.prediction_history.append({
            'timestamp': timestamp or datetime.now().isoformat(),
            'price': price,
            'result': base_result,
            'news': news
        })
        
        return base_result
    
    def _analyze_news(self, news_list):
        """
        分析新闻情绪和影响
        
        返回:
            dict: {
                'overall_sentiment': float,  # -1 到 1
                'impact_level': str,          # low/medium/high
                'key_themes': list,           # 关键主题
                'predicted_market_reaction': str  # 预测市场反应
            }
        """
        if not news_list:
            return None
        
        # 计算整体情绪
        sentiments = [n.get('sentiment', 0) for n in news_list]
        overall_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0
        
        # 判断影响级别
        if abs(overall_sentiment) > 0.7:
            impact_level = 'high'
        elif abs(overall_sentiment) > 0.3:
            impact_level = 'medium'
        else:
            impact_level = 'low'
        
        # 提取关键主题
        key_themes = []
        for news in news_list:
            if 'title' in news:
                # 简化版：提取关键词
                title = news['title']
                if '战争' in title or '冲突' in title:
                    key_themes.append('地缘政治')
                if '经济' in title or 'GDP' in title:
                    key_themes.append('经济数据')
                if '央行' in title or '利率' in title:
                    key_themes.append('货币政策')
        
        # 预测市场反应
        if overall_sentiment > 0.5:
            predicted_reaction = 'positive'
        elif overall_sentiment < -0.5:
            predicted_reaction = 'negative'
        else:
            predicted_reaction = 'neutral'
        
        return {
            'overall_sentiment': overall_sentiment,
            'impact_level': impact_level,
            'key_themes': list(set(key_themes)),
            'predicted_market_reaction': predicted_reaction,
            'news_count': len(news_list)
        }
    
    def _integrate_news(self, base_result, news_analysis):
        """
        将新闻分析整合到基础预测中
        
        调整概率和建议
        """
        sentiment = news_analysis['overall_sentiment']
        impact = news_analysis['impact_level']
        
        # 调整综合概率
        if impact == 'high':
            # 高影响新闻会显著增加或减少概率
            adjustment = sentiment * 0.2  # ±20%
            base_result['probability'] = max(0.1, min(0.95, 
                base_result['probability'] + adjustment))
        
        # 在结果中添加新闻分析
        base_result['news_analysis'] = news_analysis
        
        # 调整交易建议
        if impact == 'high':
            if sentiment > 0.5 and base_result['recommendation']['action'] == 'sell':
                # 好消息但建议卖出 = 矛盾，需要谨慎
                base_result['recommendation']['suggestion'] += '\n⚠️ 注意：好消息与预测矛盾，需谨慎'
            elif sentiment < -0.5 and base_result['recommendation']['action'] == 'buy':
                # 坏消息但建议买入 = 矛盾
                base_result['recommendation']['suggestion'] += '\n⚠️ 注意：坏消息与预测矛盾，需谨慎'
        
        return base_result
    
    def _generate_learning_opportunity(self, result, news):
        """
        生成学习机会
        
        当发生特定事件时，记录市场反应，用于未来学习
        """
        if not news:
            return None
        
        learning = {
            'event_type': 'news_release',
            'market_state_before': result['physics']['phase']['phase'],
            'hexagram': result['iching']['name'] if result['iching'] else None,
            'probability_before': result['probability'],
            'news_sentiment': result.get('news_analysis', {}).get('overall_sentiment', 0),
            'learning_points': []
        }
        
        # 生成学习要点
        if result.get('news_analysis'):
            impact = result['news_analysis']['impact_level']
            if impact == 'high':
                learning['learning_points'].append(
                    f"高影响新闻（情绪: {result['news_analysis']['overall_sentiment']:.2f}）"
                )
                learning['learning_points'].append(
                    f"预测市场反应: {result['news_analysis']['predicted_market_reaction']}"
                )
                learning['learning_points'].append(
                    "待观察：实际市场反应是否与预测一致"
                )
        
        return learning
    
    def record_actual_result(self, predicted_result, actual_outcome):
        """
        记录实际结果，用于学习和优化
        
        参数:
            predicted_result: 预测结果
            actual_outcome: 实际结果 {'direction': 'up'/'down', 'profit': float}
        """
        # 更新准确率统计
        self.accuracy_stats['total'] += 1
        
        predicted_action = predicted_result['recommendation']['action']
        actual_direction = actual_outcome['direction']
        
        # 判断是否预测正确
        is_correct = (
            (predicted_action == 'buy' and actual_direction == 'up') or
            (predicted_action == 'sell' and actual_direction == 'down') or
            (predicted_action == 'wait' and actual_direction == 'neutral')
        )
        
        if is_correct:
            self.accuracy_stats['correct'] += 1
        
        # 按卦象统计
        hexagram_name = predicted_result['iching']['name'] if predicted_result['iching'] else 'unknown'
        if hexagram_name not in self.accuracy_stats['by_hexagram']:
            self.accuracy_stats['by_hexagram'][hexagram_name] = {'total': 0, 'correct': 0}
        
        self.accuracy_stats['by_hexagram'][hexagram_name]['total'] += 1
        if is_correct:
            self.accuracy_stats['by_hexagram'][hexagram_name]['correct'] += 1
        
        # 保存到历史
        self.prediction_history[-1]['actual_outcome'] = actual_outcome
        self.prediction_history[-1]['is_correct'] = is_correct
        
        return is_correct
    
    def get_learning_report(self):
        """
        生成学习报告
        
        显示哪些卦象最准确，哪些情况下预测失败
        """
        if self.accuracy_stats['total'] == 0:
            return "暂无学习数据"
        
        accuracy = self.accuracy_stats['correct'] / self.accuracy_stats['total']
        
        report = []
        report.append("=" * 50)
        report.append(f"📚 {self.name} - 学习报告")
        report.append("=" * 50)
        report.append(f"总预测次数: {self.accuracy_stats['total']}")
        report.append(f"正确次数: {self.accuracy_stats['correct']}")
        report.append(f"整体准确率: {accuracy:.2%}")
        report.append("")
        
        report.append("📊 按卦象统计:")
        for hexagram, stats in self.accuracy_stats['by_hexagram'].items():
            if stats['total'] > 0:
                acc = stats['correct'] / stats['total']
                report.append(f"  - {hexagram}: {acc:.2%} ({stats['correct']}/{stats['total']})")
        
        report.append("=" * 50)
        
        return "\n".join(report)
    
    def save_system(self, filepath='nextgen_system.json'):
        """保存系统状态"""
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
        
        data = {
            'prediction_history': convert_datetime(self.prediction_history),
            'accuracy_stats': self.accuracy_stats,
            'news_history': self.news_history
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def optimize_from_learning(self):
        """
        从学习历史中优化系统
        
        根据历史准确率调整：
        1. 卦象权重
        2. 新闻影响权重
        3. 物理因子权重
        """
        # 简化版：输出优化建议
        suggestions = []
        
        if self.accuracy_stats['total'] < 10:
            suggestions.append("数据不足，需要更多预测历史才能优化")
            return suggestions
        
        # 检查哪些卦象最准确
        best_hexagram = None
        best_accuracy = 0
        
        for hexagram, stats in self.accuracy_stats['by_hexagram'].items():
            if stats['total'] >= 3:  # 至少3次预测
                acc = stats['correct'] / stats['total']
                if acc > best_accuracy:
                    best_accuracy = acc
                    best_hexagram = hexagram
        
        if best_hexagram:
            suggestions.append(f"最准卦象: {best_hexagram} (准确率: {best_accuracy:.2%})")
            suggestions.append(f"建议：当此卦象出现时，可增加权重")
        
        # 检查整体准确率
        overall_accuracy = self.accuracy_stats['correct'] / self.accuracy_stats['total']
        if overall_accuracy < 0.5:
            suggestions.append("⚠️ 整体准确率低于50%，需要调整模型")
        elif overall_accuracy > 0.7:
            suggestions.append("✅ 整体准确率高于70%，模型表现良好")
        
        return suggestions

class RangeDirectionPredictor:
    """
    预测系统 - 独立子模块

    目标：
    1. 预测今日波幅点数
    2. 预测今日升/跌概率
    """

    def __init__(self):
        self.history = []

    def predict_range(self, open_price, prev_close, avg_range_20, avg_range_10, overnight_change, us_bias, min_floor=120):
        """
        预测今日波幅点数（与预测直接相关）

        参数:
            min_floor: 波幅下限（点），基于历史最小日波幅，避免出现不合理的小值

        返回:
            dict: {'predicted_range': float, 'confidence': float}
        """
        try:
            # 基础：最近 10 天与 20 天平均波幅的加权平均
            base = avg_range_10 * 0.6 + avg_range_20 * 0.4
            score = base

            # 隔夜跳空幅度大 → 今日波幅可能更大
            gap = abs(overnight_change or 0)
            if gap > 150:
                score *= 1.15
            elif gap > 80:
                score *= 1.08
            elif gap < 20:
                score *= 0.9

            # 美股方向 bias（用亚洲市场是否通常跟随隔夜美股）
            if us_bias == 'down':
                score *= 1.05
            elif us_bias == 'up':
                score *= 0.95

            # 与开市价/昨收之间的 morning range 反差做微调
            start_move = abs((open_price or 0) - (prev_close or 0))
            if start_move > 120:
                score *= 1.07

            predicted_range = max(min_floor, round(score / 5) * 5)
            confidence = 0.55 if base > 0 else 0.45
            return {'predicted_range': predicted_range, 'confidence': confidence}
        except Exception:
            return {'predicted_range': min_floor, 'confidence': 0.4}

    def predict_direction(self, price, prev_close, overnight_change, us_bias, news_sentiment, iching_bias, volatility):
        """
        预测今日升/跌准确率

        返回:
            dict: {'up_prob': 0.5, 'down_prob': 0.5, 'neutral_bias': True}
        """
        try:
            factors = []

            # 开盘与隔夜变化
            move = (price or 0) - (prev_close or 0)
            factors.append(('隔夜变化', 0.55 if move < 0 else 0.45 if move > 0 else 0.5, 0.25))

            # 美股 bias
            if us_bias == 'down':
                factors.append(('美股偏空', 0.65, 0.2))
            elif us_bias == 'up':
                factors.append(('美股偏多', 0.35, 0.2))
            else:
                factors.append(('美股中性', 0.5, 0.15))

            # 新闻情绪
            if news_sentiment is not None:
                if news_sentiment > 0.15:
                    factors.append(('新闻偏多', 0.38, 0.15))
                elif news_sentiment < -0.15:
                    factors.append(('新闻偏空', 0.62, 0.15))
                else:
                    factors.append(('新闻中性', 0.5, 0.1))

            # 易经 bias
            if iching_bias == 'bullish':
                factors.append(('卦象偏多', 0.38, 0.15))
            elif iching_bias == 'bearish':
                factors.append(('卦象偏空', 0.62, 0.15))
            else:
                factors.append(('卦象中性', 0.5, 0.1))

            # 波动率惩罚：高波幅时方向不确定性上升
            if volatility and volatility > 0.003:
                factors.append(('高波幅', 0.5, 0.1))

            up_prob = sum(w * (0.7 if desc.endswith('偏多') or desc.endswith('偏空') == False and name in ['隔夜变化'] and move > 0 else 0.3 if desc.endswith('偏空') else 0.5) for desc, val, w in factors) / sum(w for _, _, w in factors)
            # fallback simple weighted
            up_prob = sum(v*w for _, v, w in factors) / sum(w for _, _, w in factors)

            return {
                'up_prob': round(max(0.05, min(0.95, up_prob)), 3),
                'down_prob': round(max(0.05, min(0.95, 1 - up_prob)), 3),
                'bias': '偏多' if up_prob >= 0.55 else '偏空' if up_prob <= 0.45 else '中性',
            }
        except Exception:
            return {'up_prob': 0.5, 'down_prob': 0.5, 'bias': '中性'}

