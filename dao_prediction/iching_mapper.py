"""
易经映射器 - 将市场状态映射到64卦
"""

class IChingMapper:
    """
    易经64卦映射器
    将市场状态（阳爻/阴爻）映射到对应的卦象
    """
    
    # 64卦定义 (卦名, 卦象, 交易含义)
    HEXAGRAMS = {
        # 乾宫 (纯阳开始)
        1: {
            "name": "乾为天",
            "symbol": "䷀",
            "yang_lines": 6,
            "meaning": "刚健中正，纯阳刚正。市场强势上涨，动能充足。但阳极必阴，需警惕反转。",
            "trade_suggestion": "可持有多头，但设置紧密止盈。避免追高。",
            "signal": "strong_bullish",
            "probability": 0.85
        },
        2: {
            "name": "坤为地",
            "symbol": "䷁",
            "yang_lines": 0,
            "meaning": "柔顺伸展，纯阴至顺。市场强势下跌，空头主导。但阴极必阳，可能反弹。",
            "trade_suggestion": "可持有空头，或等待反弹信号再入场。",
            "signal": "strong_bearish",
            "probability": 0.85
        },
        3: {
            "name": "水雷屯",
            "symbol": "䷂",
            "yang_lines": 2,
            "meaning": "初生艰难，万事起头难。市场处于底部震荡，方向不明。",
            "trade_suggestion": "观望为主，可小仓位试探。",
            "signal": "neutral",
            "probability": 0.55
        },
        4: {
            "name": "山水蒙",
            "symbol": "䷃",
            "yang_lines": 2,
            "meaning": "蒙昧不明，需要启蒙。市场混沌，缺乏明确方向。",
            "trade_suggestion": "等待明确信号，不要盲目入场。",
            "signal": "neutral",
            "probability": 0.50
        },
        5: {
            "name": "水天需",
            "symbol": "䷄",
            "yang_lines": 3,
            "meaning": "等待时机，云在天上。市场蓄势待发，需要耐心等待。",
            "trade_suggestion": "耐心等待突破信号，可提前布局。",
            "signal": "bullish_wait",
            "probability": 0.65
        },
        6: {
            "name": "天水讼",
            "symbol": "䷅",
            "yang_lines": 3,
            "meaning": "争讼不休，阴阳相争。市场多空激烈争夺，波动加剧。",
            "trade_suggestion": "短线操作为主，快进快出。",
            "signal": "volatile",
            "probability": 0.60
        },
        7: {
            "name": "地水师",
            "symbol": "䷆",
            "yang_lines": 1,
            "meaning": "众阴顺一阳，军队出征。大资金入场，方向明确。",
            "trade_suggestion": "跟随大资金方向，顺势而为。",
            "signal": "trend_following",
            "probability": 0.70
        },
        8: {
            "name": "水地比",
            "symbol": "䷇",
            "yang_lines": 1,
            "meaning": "亲比和睦，阴顺阳。市场和谐上涨，良性回调。",
            "trade_suggestion": "可逢低买入，持有待涨。",
            "signal": "bullish",
            "probability": 0.68
        },
        9: {
            "name": "风天小畜",
            "symbol": "䷈",
            "yang_lines": 4,
            "meaning": "小有蓄积，但力量不足。市场小幅上涨，但后劲不足。",
            "trade_suggestion": "可短线操作，但不要期望大涨。",
            "signal": "weak_bullish",
            "probability": 0.58
        },
        10: {
            "name": "天泽履",
            "symbol": "䷉",
            "yang_lines": 4,
            "meaning": "脚踏实地，谨慎行事。市场上涨但需谨慎，可能遇到阻力。",
            "trade_suggestion": "可买入，但设置止损。",
            "signal": "bullish_cautious",
            "probability": 0.62
        },
        11: {
            "name": "地天泰",
            "symbol": "䷊",
            "yang_lines": 3,
            "meaning": "小往大来，吉亨。市场健康上涨，阴阳交泰。",
            "trade_suggestion": "积极买入，持有多头。",
            "signal": "strong_bullish",
            "probability": 0.78
        },
        12: {
            "name": "天地否",
            "symbol": "䷋",
            "yang_lines": 3,
            "meaning": "大往小来，不利君子。市场转弱，阴阳不交。",
            "trade_suggestion": "减仓或离场，避免持有多头。",
            "signal": "bearish",
            "probability": 0.72
        },
        13: {
            "name": "天火同人",
            "symbol": "䷌",
            "yang_lines": 4,
            "meaning": "同道相合，众人一心。市场共识形成，方向明确。",
            "trade_suggestion": "跟随市场共识，顺势操作。",
            "signal": "bullish",
            "probability": 0.75
        },
        14: {
            "name": "火天大有",
            "symbol": "䷍",
            "yang_lines": 5,
            "meaning": "大有收获，丰盛之时。市场大涨，获利丰厚。",
            "trade_suggestion": "可持有多头，但警惕过热。",
            "signal": "strong_bullish",
            "probability": 0.82
        },
        15: {
            "name": "地山谦",
            "symbol": "䷎",
            "yang_lines": 2,
            "meaning": "谦逊低调，不张扬。市场温和上涨，低调而行。",
            "trade_suggestion": "可稳健买入，不追高。",
            "signal": "bullish_steady",
            "probability": 0.65
        },
        16: {
            "name": "雷地豫",
            "symbol": "䷏",
            "yang_lines": 2,
            "meaning": "愉悦安乐，但需警惕。市场乐观，但可能过度。",
            "trade_suggestion": "可短线操作，但不要贪心。",
            "signal": "bullish_risk",
            "probability": 0.60
        },
        # 继续添加更多卦象...
        29: {
            "name": "坎为水",
            "symbol": "䷜",
            "yang_lines": 2,
            "meaning": "险陷重重，需谨慎。市场处于危险之中，需小心应对。",
            "trade_suggestion": "减仓观望，避免重仓。",
            "signal": "bearish_cautious",
            "probability": 0.65
        },
        30: {
            "name": "离为火",
            "symbol": "䷝",
            "yang_lines": 4,
            "meaning": "光明照耀，但火性炎上。市场快速上涨，但可能过热。",
            "trade_suggestion": "可短线追涨，但警惕快速回调。",
            "signal": "bullish_overheated",
            "probability": 0.75
        },
        43: {
            "name": "泽天夬",
            "symbol": "䷪",
            "yang_lines": 5,
            "meaning": "决断分明，当机立断。市场突破在即，需要果断。",
            "trade_suggestion": "可积极买入，果断操作。",
            "signal": "breakout",
            "probability": 0.73
        },
        44: {
            "name": "天风姤",
            "symbol": "䷫",
            "yang_lines": 4,
            "meaning": "不期而遇，意外之喜。市场可能出现意外行情。",
            "trade_suggestion": "保持灵活，准备应对意外。",
            "signal": "unexpected",
            "probability": 0.55
        },
        49: {
            "name": "泽火革",
            "symbol": "䷰",
            "yang_lines": 3,
            "meaning": "变革之时，破旧立新。市场发生重大变化，趋势可能反转。",
            "trade_suggestion": "密切关注，准备调整仓位。",
            "signal": "reversal",
            "probability": 0.65
        },
        50: {
            "name": "火风鼎",
            "symbol": "䷱",
            "yang_lines": 4,
            "meaning": "鼎新之时，焕然一新。市场焕发新生，可能开启新趋势。",
            "trade_suggestion": "可积极布局，迎接新趋势。",
            "signal": "new_trend",
            "probability": 0.70
        },
        55: {
            "name": "雷火丰",
            "symbol": "䷶",
            "yang_lines": 4,
            "meaning": "丰盛之时，但需节制。市场大涨，但需警惕反转。",
            "trade_suggestion": "可持有，但准备获利了结。",
            "signal": "peak_warning",
            "probability": 0.68
        },
        63: {
            "name": "水火既济",
            "symbol": "䷾",
            "yang_lines": 3,
            "meaning": "事已成，阴阳和谐。市场达到平衡，可能盘整。",
            "trade_suggestion": "可获利了结，等待新方向。",
            "signal": "balanced",
            "probability": 0.60
        },
        64: {
            "name": "火水未济",
            "symbol": "䷿",
            "yang_lines": 3,
            "meaning": "事未成，阴阳不调。市场混乱，方向不明。",
            "trade_suggestion": "观望为主，等待形势明朗。",
            "signal": "unclear",
            "probability": 0.45
        }
    }
    
    def __init__(self):
        self.current_hexagram = None
    
    def map_to_hexagram(self, market_state):
        """
        根据市场状态映射到卦象（改进版）
        
        参数:
            market_state: dict {
                'trend_strength': float,  # 趋势强度 (-1 到 1)
                'volatility': float,      # 波动率
                'momentum': dict,        # 动量方向和强度
                'yang_ratio': float,      # 阳爻比例 (0-1)
                'entropy': float,         # 市场熵
                'phase': dict             # 市场相
            }
        
        返回:
            dict: 卦象信息
        """
        # 提取关键信息
        yang_ratio = market_state.get('yang_ratio', 0.5)
        entropy = market_state.get('entropy', 0.5)
        phase = market_state.get('phase', {})
        phase_type = phase.get('phase', 'neutral')
        
        # 计算阳爻数量
        yang_lines = round(yang_ratio * 6)
        
        # 根据市场状态选择最合适的卦象
        candidates = []
        
        for num, hexagram in self.HEXAGRAMS.items():
            score = 0
            
            # 1. 阳爻比例匹配度 (权重 0.3)
            hexagram_yang = hexagram.get('yang_lines', 3) / 6
            yang_score = 1.0 - abs(yang_ratio - hexagram_yang)
            score += yang_score * 0.3
            
            # 2. 市场相匹配度 (权重 0.4)
            signal = hexagram.get('signal', 'neutral')
            
            if phase_type == 'bull':
                if 'bullish' in signal or signal == 'strong_bullish':
                    score += 0.4
            elif phase_type == 'bear':
                if 'bearish' in signal or signal == 'strong_bearish':
                    score += 0.4
            elif phase_type == 'neutral':
                if signal == 'neutral' or 'wait' in signal:
                    score += 0.4
            elif phase_type == 'transition':
                if 'reversal' in signal or 'volatile' in signal:
                    score += 0.4
            
            # 3. 熵匹配度 (权重 0.3)
            # 高熵 = 混乱 = 对应混乱的卦象
            if entropy > 0.7:
                if signal in ['volatile', 'unclear', 'neutral']:
                    score += 0.3
            else:
                if signal not in ['volatile', 'unclear']:
                    score += 0.3
            
            candidates.append((num, score))
        
        # 选择得分最高的卦象
        if candidates:
            best_match = max(candidates, key=lambda x: x[1])
            num = best_match[0]
            
            self.current_hexagram = self.HEXAGRAMS[num].copy()
            self.current_hexagram['number'] = num
            return self.current_hexagram
        
        return None
    
    def get_trade_recommendation(self, hexagram):
        """
        根据卦象给出交易建议
        
        返回:
            dict: {
                'action': 'buy'/'sell'/'wait',
                'suggestion': str,
                'probability': float,
                'risk_level': str
            }
        """
        if not hexagram:
            return None
        
        signal = hexagram.get('signal', 'neutral')
        
        recommendations = {
            'strong_bullish': {
                'action': 'buy',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'medium'
            },
            'bullish': {
                'action': 'buy',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'low'
            },
            'strong_bearish': {
                'action': 'sell',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'medium'
            },
            'bearish': {
                'action': 'sell',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'low'
            },
            'neutral': {
                'action': 'wait',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'high'
            },
            'volatile': {
                'action': 'scalp',
                'suggestion': hexagram['trade_suggestion'],
                'probability': hexagram['probability'],
                'risk_level': 'high'
            }
        }
        
        return recommendations.get(signal, {
            'action': 'wait',
            'suggestion': '观望',
            'probability': 0.5,
            'risk_level': 'high'
        })
