#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trading Core - Headless trading system (no tkinter)
All logic from hsi.5.1.py TradingSystem, refactored for web.
Emits state via callback for WebSocket broadcasting.
"""

import datetime
import threading
import time
import json
import os
import csv
import queue
from collections import deque

from engine import (
    DEFAULT_BALANCE, EmailNotifier, DataEngine, TripleSessionManager,
    MultiSignalEngine, CooldownManager, DailyRiskGuard,
    AIStrategy, USMarketDataEngine, FiftyPointAnalyzer,
    LastTradingDayResolver
)
from mse_enhanced import EnhancedMSE


class TradingCore:
    def __init__(self, working_dir=None):
        if working_dir is None:
            working_dir = os.path.dirname(os.path.abspath(__file__))
        self.working_dir = working_dir
        os.chdir(working_dir)
        os.makedirs("trade_logs", exist_ok=True)
        os.makedirs("market_data", exist_ok=True)

        self.running = True
        self.state = self._load_state()
        self.point_value = self.state.get("point_value", 50)

        self.email_notifier = EmailNotifier(working_dir=working_dir)
        self.data_engine = DataEngine()
        self.session_mgr = TripleSessionManager(self.state)

        self.us_market = USMarketDataEngine(interval=180)
        threading.Thread(target=self.us_market.fetch_loop, daemon=True).start()

        self.morning_close_price = self.state.get("morning_close_price", 0.0)
        self.afternoon_close_price = self.state.get("afternoon_close_price", 0.0)
        self.yesterday_close = self.state.get("yesterday_close", 0.0)
        self.night_close_price = self.state.get("night_close_price", 0.0)
        self.morning_close_recorded = self.state.get("morning_close_recorded", False)
        self.afternoon_close_recorded = self.state.get("afternoon_close_recorded", False)
        self.night_close_recorded = self.state.get("night_close_recorded", False)
        ai_fixed_sl = self.state.get("ai_fixed_sl", 50)
        self.ai_strategy = AIStrategy(self.email_notifier, fixed_sl=ai_fixed_sl)
        self.ai_enabled = self.state.get("ai_enabled", True)
        self.ai_strategy.restore_state(self.state.get('ai_strategy_state', {}))

        self.positions = {}
        for acc in ['human', 'mech_200', 'mech_150', 'mech_100', 'ai', 'mse']:
            self.positions[acc] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}

        self.pending_buy_order = None
        self.pending_sell_order = None
        self.manual_tp_value = self.state.get("manual_tp_default", 50)
        self.manual_sl_value = self.state.get("manual_sl_default", 50)

        self.history_price = deque(maxlen=200)
        self.history_50 = deque(maxlen=50)
        self.history_100 = deque(maxlen=50)
        self._last_50_level = None
        self._last_50_price = None
        self._last_100_level = None
        self._last_100_price = None
        self._prev_sess_for_levels = None
        self.last_record_min = -1
        self.force_closed_session = None
        self._prev_session = None

        max_per_hour = self.state.get('mse_max_per_hour', 3)
        self.multi_signal_engine = MultiSignalEngine(max_per_hour=max_per_hour)
        self.multi_signal_engine.restore_state(self.state.get('multi_signal_state', {}))

        cooldown_min = self.state.get('cooldown_minutes', 15)
        self.cooldown_mgr = CooldownManager(cooldown_minutes=cooldown_min)
        self.cooldown_mgr.restore_state(self.state.get('cooldown_state', {}))

        max_daily_loss = self.state.get('max_daily_loss_pts', -3000)
        self.risk_guard = DailyRiskGuard(max_daily_loss_pts=max_daily_loss)
        self.risk_guard.restore_state(self.state.get('risk_guard_state', {}))

        self.mse_trade_count_today = self.state.get('mse_trade_count_today', 0)

        self.day_high = self.state.get("day_high", 0.0)
        self.day_low = self.state.get("day_low", 0.0)
        day_last_str = self.state.get("day_last_date")
        self.day_last_date = datetime.date.fromisoformat(day_last_str) if day_last_str else None

        self.night_high = self.state.get("night_high", 0.0)
        self.night_low = self.state.get("night_low", 0.0)
        night_start_str = self.state.get("night_last_start_date")
        self.night_last_start_date = datetime.date.fromisoformat(night_start_str) if night_start_str else None

        self.manual_today_trades = 0
        self.manual_today_wins = 0
        self.manual_today_losses = 0
        self.manual_today_pnl_sum = 0

        self.fifty_point_analyzer = FiftyPointAnalyzer(maxlen=80)
        self.fifty_point_analyzer.restore_state(self.state.get('fifty_point_analyzer', {}))

        self.trade_log = deque(maxlen=200)
        self._load_trade_log()

        # 机械策略已移除，保留空字典兼容旧代码路径
        self.strategies = {k: type('DummyStrat', (), {'clear_session_state': lambda self, sess, keep_pending=True: None})() for k in ['mech_200', 'mech_150', 'mech_100']}
        self.mech_enabled = {'mech_200': True, 'mech_150': True, 'mech_100': True}

        # P2: Enhanced MSE
        self.enhanced_mse = EnhancedMSE(working_dir=working_dir)
        self._restore_positions()

        # 跨世代预测系统（道·预测）
        try:
            # 直接导入（因为 dao_prediction 已经在 hsi_web 目录中）
            from dao_prediction_integration import DaoPredictionIntegration
            self.dao_predictor = DaoPredictionIntegration(self)
            print("✅ 跨世代预测系统已加载")
        except Exception as e:
            print(f"⚠️ 跨世代预测系统加载失败: {e}")
            import traceback
            traceback.print_exc()
            self.dao_predictor = None

        self._on_state_callback = None

        self.thread_data = threading.Thread(target=self.data_engine.fetch_data, daemon=True)
        self.thread_data.start()
        self.thread_recorder = threading.Thread(target=self._market_data_recorder, daemon=True)
        self.thread_recorder.start()

        self._update_thread = threading.Thread(target=self._update_loop, daemon=True)
        self._update_thread.start()

    def set_state_callback(self, callback):
        self._on_state_callback = callback

    def _emit_state(self):
        if self._on_state_callback:
            try:
                self._on_state_callback(self.get_full_state())
            except Exception as e:
                print(f"Emit state error: {e}")

    def _load_state(self):
        default = {
            "version": "17.5-web",
            "date": datetime.datetime.now().strftime("%Y-%m-%d"),
            "human_balance": DEFAULT_BALANCE, "human_today_pnl": 0, "human_total_pnl": 0,
            "human_today_wins": 0, "human_today_losses": 0, "human_total_wins": 0, "human_total_losses": 0,
            "mech_200_balance": DEFAULT_BALANCE, "mech_200_today_pnl": 0,            "mech_200_today_wins": 0, "mech_200_today_losses": 0, "mech_200_total_wins": 0,            "mech_150_balance": DEFAULT_BALANCE, "mech_150_today_pnl": 0,            "mech_150_today_wins": 0, "mech_150_today_losses": 0, "mech_150_total_wins": 0,            "mech_100_balance": DEFAULT_BALANCE, "mech_100_today_pnl": 0,            "mech_100_today_wins": 0, "mech_100_today_losses": 0, "mech_100_total_wins": 0,            "mech_balance": DEFAULT_BALANCE, "mech_today_pnl": 0,            "mech_today_wins": 0, "mech_today_losses": 0, "mech_total_wins": 0,            "ai_balance": DEFAULT_BALANCE, "ai_today_pnl": 0, "ai_total_pnl": 0,
            "ai_today_wins": 0, "ai_today_losses": 0, "ai_total_wins": 0, "ai_total_losses": 0,
            "mse_balance": DEFAULT_BALANCE, "mse_today_pnl": 0, "mse_total_pnl": 0,
            "mse_today_wins": 0, "mse_today_losses": 0, "mse_total_wins": 0, "mse_total_losses": 0,
            "point_value": 50,
            "mech_200_enabled": True, "mech_150_enabled": True,            "ai_enabled": True,
            "mech_200_state": {}, "mech_150_state": {},            "morning_open": 0, "morning_high": 0, "morning_low": 0, "morning_close": 0, "morning_initialized": False,
            "afternoon_open": 0, "afternoon_high": 0, "afternoon_low": 0, "afternoon_close": 0,
            "afternoon_initialized": False,
            "night_open": 0, "night_high": 0, "night_low": 0, "night_close": 0, "night_initialized": False,
            "night_start_date": None,
            "morning_contract_month": None, "afternoon_contract_month": None, "night_contract_month": None,
            "morning_close_price": 0.0, "afternoon_close_price": 0.0,
            "yesterday_close": 0.0, "night_close_price": 0.0,
            "morning_close_recorded": False, "afternoon_close_recorded": False, "night_close_recorded": False,
            "ai_strategy_state": {},
            "manual_tp_default": 50, "manual_sl_default": 50,
            "day_high": 0.0, "day_low": 0.0, "day_last_date": None,
            "night_high": 0.0, "night_low": 0.0, "night_last_start_date": None,
            "ai_fixed_sl": 50, "fifty_point_analyzer": {},
        }
        if os.path.exists("hsi_state.json"):
            try:
                with open("hsi_state.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("date") != default["date"]:
                    for acc in ["human", "mech_200", "mech_150", "mech_100", "mech", "ai", "mse"]:
                        data[f"{acc}_today_pnl"] = 0
                        data[f"{acc}_today_wins"] = 0
                        data[f"{acc}_today_losses"] = 0
                    data["mse_trade_count_today"] = 0
                    data["date"] = default["date"]
                for k, v in default.items():
                    data.setdefault(k, v)
                return data
            except:
                return default
        return default

    def _save_state(self):
        self.session_mgr.save_to_state(self.state)
        self.state["point_value"] = self.point_value
        self.state["ai_enabled"] = self.ai_enabled
        self.state['ai_strategy_state'] = self.ai_strategy.get_state()
        self.state["ai_fixed_sl"] = self.ai_strategy.fixed_sl
        self.state['multi_signal_state'] = self.multi_signal_engine.get_state()
        self.state['cooldown_state'] = self.cooldown_mgr.get_state()
        self.state['risk_guard_state'] = self.risk_guard.get_state()
        self.state['mse_trade_count_today'] = self.mse_trade_count_today
        self.state["morning_close_price"] = self.morning_close_price
        self.state["afternoon_close_price"] = self.afternoon_close_price
        self.state["yesterday_close"] = self.yesterday_close
        self.state["night_close_price"] = self.night_close_price
        self.state["morning_close_recorded"] = self.morning_close_recorded
        self.state["afternoon_close_recorded"] = self.afternoon_close_recorded
        self.state["night_close_recorded"] = self.night_close_recorded
        for user in self.positions.keys():
            self.state[f"{user}_pos"] = self.positions[user]["pos"]
            self.state[f"{user}_entry"] = self.positions[user]["entry"]
            self.state[f"{user}_tp"] = self.positions[user]["tp"]
            self.state[f"{user}_sl"] = self.positions[user]["sl"]
        self.state["manual_tp_default"] = self.manual_tp_value if self.manual_tp_value is not None else 50
        self.state["manual_sl_default"] = self.manual_sl_value if self.manual_sl_value is not None else 50
        self.state['fifty_point_analyzer'] = self.fifty_point_analyzer.get_state()
        self.state["day_high"] = self.day_high
        self.state["day_low"] = self.day_low
        self.state["day_last_date"] = self.day_last_date.isoformat() if self.day_last_date else None
        self.state["night_high"] = self.night_high
        self.state["night_low"] = self.night_low
        self.state["night_last_start_date"] = self.night_last_start_date.isoformat() if self.night_last_start_date else None
        with open("hsi_state.json", "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=4, ensure_ascii=False)

    def _restore_positions(self):
        for user in self.positions.keys():
            pos = self.state.get(f"{user}_pos", 0)
            if pos != 0:
                self.positions[user]["pos"] = pos
                self.positions[user]["entry"] = self.state.get(f"{user}_entry", 0)
                self.positions[user]["tp"] = self.state.get(f"{user}_tp", 0)
                self.positions[user]["sl"] = self.state.get(f"{user}_sl", 0)

    def _load_trade_log(self):
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        filepath = f"trade_logs/{today}.csv"
        if not os.path.exists(filepath):
            return
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader, None)
                for row in reader:
                    if len(row) >= 6:
                        self.trade_log.append({
                            'time': row[0],
                            'user': row[1],
                            'action': row[2],
                            'direction': row[3] if len(row) > 3 else '',
                            'price': row[4] if len(row) > 4 else '',
                            'pnl': row[6] if len(row) > 6 else '',
                            'reason': row[7] if len(row) > 7 else '',
                        })
        except:
            pass

    def _log_trade_to_file(self, user, action, price, direction=0, points=0, pnl=0, reason=""):
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        filepath = f"trade_logs/{today}.csv"
        header = ["time", "user", "action", "direction", "price", "pnl_pts", "pnl_val", "note"]
        row = [datetime.datetime.now().strftime("%H:%M:%S"), user, action,
               "LONG" if direction == 1 else "SHORT" if direction == -1 else "", f"{price:.0f}", f"{points:.1f}",
               f"{pnl:.0f}", reason]
        write_header = not os.path.exists(filepath)
        with open(filepath, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow(header)
            writer.writerow(row)
        self.trade_log.append({
            'time': row[0], 'user': user, 'action': action,
            'direction': row[3], 'price': row[4],
            'pnl': row[6], 'reason': reason,
        })

    def _market_data_recorder(self):
        while self.running:
            try:
                data = self.data_engine.market_queue.get(timeout=5)
                now = datetime.datetime.now()
                if now.minute != self.last_record_min:
                    filepath = f"market_data/{now.strftime('%Y-%m-%d')}.csv"
                    header = ["timestamp", "open", "high", "low", "price", "volume", "change"]
                    write_header = not os.path.exists(filepath)
                    with open(filepath, "a", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        if write_header:
                            writer.writerow(header)
                        writer.writerow([now.strftime("%Y-%m-%d %H:%M:%S"), data['open'], data['high'], data['low'],
                                         data['price'], data['volume'], data['change']])
                    self.last_record_min = now.minute
            except queue.Empty:
                pass
            except Exception as e:
                print("Recorder error:", e)

    def _record_tick(self, price):
        if price <= 0:
            return
        level50 = int(round(price / 50.0)) * 50
        if self._last_50_level is not None and level50 != self._last_50_level:
            direction = 'up' if level50 > self._last_50_level else 'down'
            self.history_50.append((level50, direction))
            self._last_50_level = level50
            self._last_50_price = price
            self.fifty_point_analyzer.record(direction)
        elif self._last_50_level is None:
            self._last_50_level = level50
            self._last_50_price = price

        level100 = int(round(price / 100.0)) * 100
        if self._last_100_level is not None and level100 != self._last_100_level:
            direction = 'up' if level100 > self._last_100_level else 'down'
            self.history_100.append((level100, direction))
            self._last_100_level = level100
            self._last_100_price = price
        elif self._last_100_level is None:
            self._last_100_level = level100
            self._last_100_price = price
        
        # 跨世代预测：每次价格变化都进行分析
        if hasattr(self, 'dao_predictor') and self.dao_predictor:
            try:
                self.dao_predictor.on_price_update(price, 0)
            except Exception as e:
                import traceback
                print('[DAO UPDATE ERROR]', e)
                traceback.print_exc()

    def _get_session_end_datetime(self, sess, now):
        if sess == 'morning':
            return datetime.datetime.combine(now.date(), datetime.time(11, 58))
        elif sess == 'afternoon':
            return datetime.datetime.combine(now.date(), datetime.time(16, 28))
        elif sess == 'night':
            if now.time() >= self.session_mgr.START_TIMES['night']:
                end_date = now.date() + datetime.timedelta(days=1)
            else:
                end_date = now.date()
            return datetime.datetime.combine(end_date, datetime.time(2, 58))
        return None

    def _is_near_session_end(self, sess, now):
        end_dt = self._get_session_end_datetime(sess, now)
        if end_dt is None:
            return False
        delta = (end_dt - now).total_seconds()
        return 0 <= delta <= 120

    def _force_close_all_positions(self, sess_name, current_price):
        if self.positions['human']['pos'] != 0:
            self._manual_close()
        for user in ['mech_200', 'mech_150', 'mech_100']:
            if self.positions.get(user, {}).get('pos', 0) != 0:
                self._force_close_account(user)
        if self.positions['ai']['pos'] != 0:
            self._force_close_account('ai')
        if self.positions['mse']['pos'] != 0:
            self._force_close_account('mse')
        current_sess = self.session_mgr.current_session
        if current_sess:
            for strat in self.strategies.values():
                strat.clear_session_state(current_sess, keep_pending=False)
        self.force_closed_session = current_sess
        self.positions['mech'] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
        self._save_state()

    def _force_close_account(self, account):
        if self.positions[account]['pos'] == 0:
            return
        price = self.data_engine.latest_data.get('price', 0)
        if price == 0:
            return
        pos = self.positions[account]['pos']
        entry = self.positions[account]['entry']
        points = (price - entry) * pos
        commission = 50 if self.point_value == 50 else 10
        pnl = points * self.point_value - commission
        self.state[f'{account}_balance'] += pnl
        self.state[f'{account}_today_pnl'] += pnl
        self.state[f'{account}_total_pnl'] += pnl
        if points > 0:
            self.state[f'{account}_today_wins'] += 1
            self.state[f'{account}_total_wins'] += 1
        else:
            self.state[f'{account}_today_losses'] += 1
            self.state[f'{account}_total_losses'] += 1
        self.positions[account] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
        self._log_trade_to_file(account, "force_close", price, 0, points, pnl, "session_end_force_close")

    def _check_tp_sl(self, price):
        human = self.positions['human']
        if human['pos'] != 0:
            entry = human['entry']
            tp_points = human['tp']
            sl_points = human['sl']
            if tp_points is None or sl_points is None:
                return
            if human['pos'] == 1:
                if price >= entry + tp_points or price <= entry - sl_points:
                    self._manual_close(price)
            elif human['pos'] == -1:
                if price <= entry - tp_points or price >= entry + sl_points:
                    self._manual_close(price)

        for user in ['mech_200', 'mech_150', 'mech_100']:
            if self.positions.get(user, {}).get('pos', 0) != 0:
                pos = self.positions[user]['pos']
                tp = self.positions[user]['tp']
                sl = self.positions[user]['sl']
                if (pos == 1 and (price >= tp or price <= sl)) or (pos == -1 and (price <= tp or price >= sl)):
                    entry = self.positions[user]['entry']
                    points = (price - entry) * pos
                    commission = 50 if self.point_value == 50 else 10
                    pnl = points * self.point_value - commission
                    self.state[f'{user}_balance'] += pnl
                    self.state[f'{user}_today_pnl'] += pnl
                    self.state[f'{user}_total_pnl'] += pnl
                    if points > 0:
                        self.state[f'{user}_today_wins'] += 1
                        self.state[f'{user}_total_wins'] += 1
                    else:
                        self.state[f'{user}_today_losses'] += 1
                        self.state[f'{user}_total_losses'] += 1
                    _open_t = self.positions[user].get('open_time')
                    _hold_secs = int((datetime.datetime.now() - _open_t).total_seconds()) if _open_t else None
                    self.cooldown_mgr.trigger(points, hold_seconds=_hold_secs)
                    self.enhanced_mse.record_trade_result(points > 0, points)
                    display_name = user.replace('_', '').upper()
                    self.positions[user] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
                    if self.positions.get('mech', {}).get('pos', 0) != 0:
                        self.positions['mech'] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
                    self._log_trade_to_file(display_name, "close", price, 0, points, pnl)
                    self._save_state()

        if self.positions['ai']['pos'] != 0:
            pos = self.positions['ai']['pos']
            tp = self.positions['ai']['tp']
            sl = self.positions['ai']['sl']
            if (pos == 1 and (price >= tp or price <= sl)) or (pos == -1 and (price <= tp or price >= sl)):
                entry = self.positions['ai']['entry']
                points = (price - entry) * pos
                commission = 50 if self.point_value == 50 else 10
                pnl = points * self.point_value - commission
                self.state['ai_balance'] += pnl
                self.state['ai_today_pnl'] += pnl
                self.state['ai_total_pnl'] += pnl
                _open_t = self.positions['ai'].get('open_time')
                _hold_secs = int((datetime.datetime.now() - _open_t).total_seconds()) if _open_t else None
                self.cooldown_mgr.trigger(points, hold_seconds=_hold_secs)
                self.enhanced_mse.record_trade_result(points > 0, points)
                if points > 0:
                    self.state['ai_today_wins'] += 1
                    self.state['ai_total_wins'] += 1
                else:
                    self.state['ai_today_losses'] += 1
                    self.state['ai_total_losses'] += 1
                self.email_notifier.send_notification("AI 平倉",
                    f"方向: {'做多' if pos == 1 else '做空'}\n入場: {entry:.0f}\n出場: {price:.0f}\n盈虧: {pnl:+.0f}")
                self.positions['ai'] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
                self._log_trade_to_file("AI", "close", price, 0, points, pnl)
                self._save_state()

        if self.positions['mse']['pos'] != 0:
            pos = self.positions['mse']['pos']
            tp = self.positions['mse']['tp']
            sl = self.positions['mse']['sl']
            entry = self.positions['mse']['entry']
            # 防禦性檢查：若 tp/sl 等於 entry（異常值），跳過平倉判定避免即時平倉
            if tp == entry or sl == entry:
                pass  # 異常的 tp/sl，跳過本次檢查（下次 tick 前應已修正）
            elif (pos == 1 and (price >= tp or price <= sl)) or (pos == -1 and (price <= tp or price >= sl)):
                points = (price - entry) * pos
                commission = 50 if self.point_value == 50 else 10
                pnl = points * self.point_value - commission
                self.state['mse_balance'] += pnl
                self.state['mse_today_pnl'] += pnl
                self.state['mse_total_pnl'] += pnl
                _open_t = self.positions['mse'].get('open_time')
                _hold_secs = int((datetime.datetime.now() - _open_t).total_seconds()) if _open_t else None
                self.cooldown_mgr.trigger(points, hold_seconds=_hold_secs)
                self.enhanced_mse.record_trade_result(points > 0, points)
                if points > 0:
                    self.state['mse_today_wins'] += 1
                    self.state['mse_total_wins'] += 1
                else:
                    self.state['mse_today_losses'] += 1
                    self.state['mse_total_losses'] += 1
                src_label = self.multi_signal_engine.signal_source
                self.email_notifier.send_notification("MSE 平倉",
                    f"來源: {src_label}\n方向: {'做多' if pos == 1 else '做空'}\n入場: {entry:.0f}\n出場: {price:.0f}\n盈虧: {pnl:+.0f}")
                self.positions['mse'] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
                self._log_trade_to_file("MSE", "close", price, 0, points, pnl)
                self._save_state()

    def _manual_open(self, direction):
        current_sess = self.session_mgr.current_session
        if self.force_closed_session == current_sess:
            return False, "此時段已強制平倉"
        if self.positions['human']['pos'] != 0:
            return False, "已有持倉"
        price = self.data_engine.latest_data.get('price', 0)
        if price == 0:
            return False, "no valid price"
        entry = price
        tp = self.manual_tp_value if self.manual_tp_value is not None else 50
        sl = self.manual_sl_value if self.manual_sl_value is not None else 50
        self.positions['human']['pos'] = direction
        self.positions['human']['entry'] = entry
        self.positions['human']['tp'] = tp
        self.positions['human']['sl'] = sl
        self.positions['human']['open_time'] = datetime.datetime.now()
        self._log_trade_to_file("MANUAL", "open", entry, direction)
        self._save_state()
        return True, f"已開倉 {'做多' if direction == 1 else '做空'} @ {entry:.0f}"

    def _manual_close(self, price=None):
        if self.positions['human']['pos'] == 0:
            return False, "無持倉"
        if price is None:
            price = self.data_engine.latest_data.get('price', 0)
        if price == 0:
            return False, "無價格"
        pos = self.positions['human']['pos']
        entry = self.positions['human']['entry']
        points = (price - entry) * pos
        commission = 50 if self.point_value == 50 else 10
        pnl_value = points * self.point_value - commission
        self.state['human_balance'] += pnl_value
        self.state['human_today_pnl'] += pnl_value
        self.state['human_total_pnl'] += pnl_value
        if points > 0:
            self.state['human_today_wins'] += 1
            self.state['human_total_wins'] += 1
            self.manual_today_wins += 1
        else:
            self.state['human_today_losses'] += 1
            self.state['human_total_losses'] += 1
            self.manual_today_losses += 1
        self.manual_today_trades += 1
        self.manual_today_pnl_sum += pnl_value
        self.positions['human'] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
        self._log_trade_to_file("MANUAL", "close", price, 0, points, pnl_value)
        self._save_state()
        return True, f"已平倉 @ {price:.0f}, 盈虧 {pnl_value:+.0f}"

    def _mech_open(self, user, direction, price, reason, tp=None, sl=None):
        if self.positions[user]['pos'] != 0:
            return False
        if self.cooldown_mgr.is_cooling() or self.risk_guard.triggered:
            return False
        current_sess = self.session_mgr.current_session
        if self.force_closed_session == current_sess:
            return False
        strat = self.strategies[user]
        if tp is None or sl is None:
            tp = strat.tp
            sl = strat.sl
        entry = price
        if direction == 1:
            tp_abs = entry + tp
            sl_abs = entry - sl
        else:
            tp_abs = entry - tp
            sl_abs = entry + sl
        self.positions[user]['pos'] = direction
        self.positions[user]['entry'] = entry
        self.positions[user]['tp'] = tp_abs
        self.positions[user]['sl'] = sl_abs
        self.positions[user]['open_time'] = datetime.datetime.now()
        self.positions['mech']['pos'] = direction
        self.positions['mech']['entry'] = entry
        self.positions['mech']['tp'] = tp_abs
        self.positions['mech']['sl'] = sl_abs
        display_name = user.replace('_', '').upper()
        self._log_trade_to_file(display_name, "open", entry, direction, reason=reason)
        self._save_state()
        return True

    def _ai_open(self, direction, price, tp, sl, confidence):
        if self.positions['ai']['pos'] != 0:
            return False
        current_sess = self.session_mgr.current_session
        if not current_sess:
            return False
        if self.cooldown_mgr.is_cooling() or self.risk_guard.triggered:
            return False
        if self.force_closed_session == current_sess:
            return False
        if not self.ai_strategy._can_trade(current_sess, self.session_mgr):
            return False
        entry = price
        if direction == 1:
            tp_abs = entry + tp
            sl_abs = entry - sl
        else:
            tp_abs = entry - tp
            sl_abs = entry + sl
        self.positions['ai']['pos'] = direction
        self.positions['ai']['entry'] = entry
        self.positions['ai']['tp'] = tp_abs
        self.positions['ai']['sl'] = sl_abs
        self.positions['ai']['open_time'] = datetime.datetime.now()
        self._log_trade_to_file("AI", "open", entry, direction, reason=f"conf{confidence:.2f}")
        self.email_notifier.send_notification("AI 開倉",
            f"方向: {'做多' if direction == 1 else '做空'}\n入場: {entry:.0f}\n置信: {confidence:.2f}\n止盈:{tp_abs:.0f} 止損:{sl_abs:.0f}")
        self.ai_strategy.record_trade(current_sess, self.session_mgr)
        self._save_state()
        return True

    def _mse_open(self, direction, price, tp, sl, confidence):
        if self.cooldown_mgr.is_cooling() or self.risk_guard.triggered:
            return False
        if self.positions['mse']['pos'] != 0:
            return False
        current_sess = self.session_mgr.current_session
        if self.force_closed_session == current_sess:
            return False

        # 防禦性檢查：確保 tp/sl 有有效值（修復 enhanced 信號覆蓋時 tp/sl=0 導致即時平倉）
        if tp is None or tp <= 0:
            tp = 50
        if sl is None or sl <= 0:
            sl = 50

        # P2: Apply dynamic TP/SL from win rate tracker
        adj_tp, adj_sl = self.enhanced_mse.get_dynamic_tp_sl(tp, sl)
        tp, sl = adj_tp, adj_sl

        # 二次防禦：win_tracker 調整後仍確保 > 0
        if tp <= 0:
            tp = 50
        if sl <= 0:
            sl = 50

        entry = price
        if direction == 1:
            tp_abs = entry + tp
            sl_abs = entry - sl
        else:
            tp_abs = entry - tp
            sl_abs = entry + sl
        self.positions['mse']['pos'] = direction
        self.positions['mse']['entry'] = entry
        self.positions['mse']['tp'] = tp_abs
        self.positions['mse']['sl'] = sl_abs
        self.positions['mse']['open_time'] = datetime.datetime.now()
        src_label = self.multi_signal_engine.signal_source
        enhanced_info = ""
        if self.enhanced_mse.combined_signal and self.enhanced_mse.enhanced_enabled:
            enhanced_info = f" [enhanced: {self.enhanced_mse.combined_source}]"
        self._log_trade_to_file("MSE", "open", entry, direction,
                                reason=f"{src_label} conf{confidence:.2f}{enhanced_info}")
        self.multi_signal_engine.record_trade()
        self.mse_trade_count_today += 1
        self.email_notifier.send_notification("MSE 開倉",
            f"來源: {src_label}\n方向: {'做多' if direction == 1 else '做空'}\n入場: {entry:.0f}\n置信: {confidence:.2f}\n止盈:{tp_abs:.0f} 止損:{sl_abs:.0f}")
        self._save_state()
        return True

    def _update_mech_strategies(self, data, current_sess):
        # 机械策略已完全移除，直接返回
        return
        if not self.strategies:
            return
        if not current_sess:
            return
        if self.force_closed_session == current_sess:
            return
        point_val = self.point_value
        total_today_pts = sum(
            self.state.get(f'{u}_today_pnl', 0) / max(point_val, 1)
            for u in ['human', 'mech', 'ai', 'mse']
        )
        if self.risk_guard.check(total_today_pts):
            return
        if self.cooldown_mgr.is_cooling():
            return
        sess_data = self.session_mgr.get(current_sess)
        if not sess_data or not sess_data['initialized']:
            return
        current_range = sess_data['high'] - sess_data['low']

        if current_range >= 250:
            for key in ['mech_200', 'mech_150', 'mech_100']:
                self.strategies[key].clear_session_state(current_sess, keep_pending=True)
            return

        active_strategy = None
        if current_range >= 200:
            active_strategy = 'mech_200'
        elif current_range >= 150:
            active_strategy = 'mech_150'
        elif current_range >= 100:
            active_strategy = 'mech_100'

        for key in ['mech_200', 'mech_150', 'mech_100']:
            if key != active_strategy:
                self.strategies[key].clear_session_state(current_sess, keep_pending=False)
        if active_strategy is not None:
            strat = self.strategies[active_strategy]
            if self.mech_enabled[active_strategy] and self.positions[active_strategy]['pos'] == 0:
                signal, reason, tp_sl, _ = strat.update(data, self.session_mgr)
                if signal:
                    direction = 1 if signal == "做多" else -1
                    tp, sl = tp_sl
                    self._mech_open(active_strategy, direction, data['price'], reason, tp, sl)

    def _update_ai_strategy(self, data, current_sess):
        if not self.ai_enabled:
            return
        if not current_sess:
            return
        if self.force_closed_session == current_sess:
            return
        point_val = self.point_value
        total_today_pts = sum(
            self.state.get(f'{u}_today_pnl', 0) / max(point_val, 1)
            for u in ['human', 'mech', 'ai', 'mse']
        )
        if self.risk_guard.check(total_today_pts):
            return
        if self.cooldown_mgr.is_cooling():
            return
        self.ai_strategy.update(data, self.session_mgr)
        signal, conf, tp, sl = self.ai_strategy.get_signal()
        if signal and self.positions['ai']['pos'] == 0 and conf >= 0.30:
            direction = 1 if signal == 'buy' else -1
            if self._ai_open(direction, data['price'], tp, sl, conf):
                self.ai_strategy.current_signal = None

    def _update_mse_strategy(self, data, current_sess):
        if not current_sess:
            return
        if not self.multi_signal_engine.enabled:
            return
        if self.force_closed_session == current_sess:
            return
        point_val = self.point_value
        total_today_pts = sum(
            self.state.get(f'{u}_today_pnl', 0) / max(point_val, 1)
            for u in ['human', 'mech', 'ai', 'mse']
        )
        if self.risk_guard.check(total_today_pts):
            return
        if self.cooldown_mgr.is_cooling():
            return
        if not self.multi_signal_engine.can_fire():
            return
        if self.positions['mse']['pos'] != 0:
            return
        sess_data = self.session_mgr.get(current_sess)
        self.multi_signal_engine.scan(data['price'], sess_data, self.ai_strategy)

        # P2: Enhanced MSE scan
        self.enhanced_mse.record_tick(data['price'])
        base_sig = self.multi_signal_engine.current_signal
        base_conf = self.multi_signal_engine.current_confidence
        base_src = self.multi_signal_engine.signal_source
        self.enhanced_mse.scan(data['price'], sess_data, base_sig, base_conf, base_src)

        # Use enhanced signal only if it's stronger than base
        sig = base_sig
        conf = base_conf
        if self.enhanced_mse.enhanced_enabled and self.enhanced_mse.combined_signal:
            enh_conf = self.enhanced_mse.combined_confidence
            if enh_conf > conf and enh_conf >= 0.45:
                sig = self.enhanced_mse.combined_signal
                conf = enh_conf

        if not sig:
            return
        if conf < 0.45:
            return

        # 獲取 tp/sl：優先使用基礎 MSE 的值，若為 0 則從 sess_data 計算默認值
        tp_pts = self.multi_signal_engine.current_tp
        sl_pts = self.multi_signal_engine.current_sl
        if tp_pts is None or tp_pts <= 0 or sl_pts is None or sl_pts <= 0:
            # 基礎 MSE 沒有信號（enhanced 覆蓋），從時段數據計算合理 tp/sl
            sess_data_for_tp = self.session_mgr.get(current_sess)
            if sess_data_for_tp and sess_data_for_tp.get('initialized'):
                rng = sess_data_for_tp['high'] - sess_data_for_tp['low']
                tp_pts = max(50, int(rng * 0.25)) if tp_pts is None or tp_pts <= 0 else tp_pts
                sl_pts = max(50, int(rng * 0.15)) if sl_pts is None or sl_pts <= 0 else sl_pts
            else:
                tp_pts = 50 if tp_pts is None or tp_pts <= 0 else tp_pts
                sl_pts = 50 if sl_pts is None or sl_pts <= 0 else sl_pts

        direction = 1 if sig == 'buy' else -1
        self._mse_open(direction, data['price'], tp_pts, sl_pts, conf)

    def _check_pending_order(self, current_price):
        if self.pending_buy_order and current_price <= self.pending_buy_order['price']:
            entry = self.pending_buy_order['price']
            tp = self.manual_tp_value if self.manual_tp_value is not None else 50
            sl = self.manual_sl_value if self.manual_sl_value is not None else 50
            self.positions['human']['pos'] = 1
            self.positions['human']['entry'] = entry
            self.positions['human']['tp'] = tp
            self.positions['human']['sl'] = sl
            self.positions['human']['open_time'] = datetime.datetime.now()
            self._log_trade_to_file("MANUAL", "open(pending)", entry, 1)
            self.pending_buy_order = None
            self._save_state()
        if self.pending_sell_order and current_price >= self.pending_sell_order['price']:
            entry = self.pending_sell_order['price']
            tp = self.manual_tp_value if self.manual_tp_value is not None else 50
            sl = self.manual_sl_value if self.manual_sl_value is not None else 50
            self.positions['human']['pos'] = -1
            self.positions['human']['entry'] = entry
            self.positions['human']['tp'] = tp
            self.positions['human']['sl'] = sl
            self.positions['human']['open_time'] = datetime.datetime.now()
            self._log_trade_to_file("MANUAL", "open(pending)", entry, -1)
            self.pending_sell_order = None
            self._save_state()

    def _update_range_by_session(self, current_sess, price):
        now = datetime.datetime.now()
        if current_sess in ('morning', 'afternoon'):
            reset_time = datetime.datetime.combine(now.date(), datetime.time(9, 15))
            if now >= reset_time and self.day_last_date != now.date():
                self.day_high = price
                self.day_low = price
                self.day_last_date = now.date()
                self._save_state()
            else:
                if self.day_high == 0.0:
                    self.day_high = price
                    self.day_low = price
                else:
                    self.day_high = max(self.day_high, price)
                    self.day_low = min(self.day_low, price)
        elif current_sess == 'night':
            if now.time() >= self.session_mgr.START_TIMES['night']:
                start_date = now.date()
            else:
                start_date = now.date() - datetime.timedelta(days=1)
            reset_time_today = datetime.datetime.combine(now.date(), self.session_mgr.START_TIMES['night'])
            need_reset = False
            if now >= reset_time_today and self.night_last_start_date != start_date:
                need_reset = True
            if not need_reset and now < reset_time_today and self.night_last_start_date != (
                    now.date() - datetime.timedelta(days=1)):
                need_reset = True
            if need_reset:
                self.night_high = price
                self.night_low = price
                self.night_last_start_date = start_date
                self._save_state()
            else:
                if self.night_high == 0.0:
                    self.night_high = price
                    self.night_low = price
                else:
                    self.night_high = max(self.night_high, price)
                    self.night_low = min(self.night_low, price)

    def _update_loop(self):
        while self.running:
            try:
                with self.data_engine.data_lock:
                    data = self.data_engine.latest_data.copy()
                now = datetime.datetime.now()
                if data['price'] > 0:
                    self.session_mgr.update(data)
                    self.session_mgr.save_to_state(self.state)
                    self.history_price.append(data['price'])
                    self._record_tick(data['price'])

                    current_sess = self.session_mgr.current_session
                    if current_sess != self._prev_sess_for_levels:
                        self._last_50_level = None
                        self._last_50_price = None
                        self._last_100_level = None
                        self._last_100_price = None
                        if self._prev_sess_for_levels in ('morning', 'afternoon', 'night'):
                            self.fifty_point_analyzer.save_session_snapshot(self._prev_sess_for_levels)
                            self._save_state()
                        self._prev_sess_for_levels = current_sess
                        self.history_50.clear()
                        self.history_100.clear()
                        self.fifty_point_analyzer.reset()
                    if current_sess != self._prev_session:
                        if current_sess is not None:
                            self.force_closed_session = None
                        self._prev_session = current_sess

                    morning = self.session_mgr.get('morning')
                    afternoon = self.session_mgr.get('afternoon')
                    night = self.session_mgr.get('night')
                    if not self.morning_close_recorded and morning and morning['initialized']:
                        if current_sess == 'afternoon' or now.time() >= datetime.time(12, 0):
                            self.morning_close_price = morning['close']
                            self.morning_close_recorded = True
                            self._save_state()
                    if not self.afternoon_close_recorded and afternoon and afternoon['initialized']:
                        if current_sess == 'night' or now.time() >= datetime.time(16, 30):
                            self.afternoon_close_price = afternoon['close']
                            self.yesterday_close = self.afternoon_close_price
                            self.afternoon_close_recorded = True
                            self._save_state()
                    if night and night['initialized'] and night['close'] != 0:
                        if current_sess == 'morning' and not self.night_close_recorded:
                            self.night_close_price = night['close']
                            self.night_close_recorded = True
                            self._save_state()

                    if current_sess and self._is_near_session_end(current_sess, now):
                        if self.force_closed_session != current_sess:
                            self._force_close_all_positions(current_sess, data['price'])

                    self._update_mech_strategies(data, current_sess)
                    self._update_ai_strategy(data, current_sess)
                    self._update_mse_strategy(data, current_sess)
                    self._check_pending_order(data['price'])
                    self._check_tp_sl(data['price'])
                    if current_sess:
                        self._update_range_by_session(current_sess, data['price'])

                self._emit_state()
            except Exception as e:
                print(f"Update loop error: {e}")
            time.sleep(1)

    def get_full_state(self):
        data = self.data_engine.latest_data.copy()
        now = datetime.datetime.now()
        current_sess = self.session_mgr.current_session
        sess_data = self.session_mgr.get(current_sess) if current_sess else None

        accounts = {}
        for acc in ['human', 'ai', 'mse']:
            bal = self.state.get(f'{acc}_balance', DEFAULT_BALANCE)
            today_pnl = self.state.get(f'{acc}_today_pnl', 0)
            today_w = self.state.get(f'{acc}_today_wins', 0)
            today_l = self.state.get(f'{acc}_today_losses', 0)
            total_w = self.state.get(f'{acc}_total_wins', 0)
            total_l = self.state.get(f'{acc}_total_losses', 0)
            pos = self.positions[acc]['pos']
            entry = self.positions[acc]['entry']
            if acc == 'mech':
                bal = sum(self.state.get(f'{u}_balance', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
                today_pnl = sum(self.state.get(f'{u}_today_pnl', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
                today_w = sum(self.state.get(f'{u}_today_wins', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
                today_l = sum(self.state.get(f'{u}_today_losses', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
                total_w = sum(self.state.get(f'{u}_total_wins', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
                total_l = sum(self.state.get(f'{u}_total_losses', 0) for u in ['mech_200', 'mech_150', 'mech_100'])
            realtime_pnl = 0
            if pos != 0 and data.get('price', 0) > 0:
                realtime_pnl = (data['price'] - entry) * pos
            accounts[acc] = {
                'balance': bal,
                'today_pnl': today_pnl,
                'today_wins': today_w,
                'today_losses': today_l,
                'total_wins': total_w,
                'total_losses': total_l,
                'position': pos,
                'entry': entry,
                'tp': self.positions[acc]['tp'],
                'sl': self.positions[acc]['sl'],
                'realtime_pnl_pts': realtime_pnl,
                'realtime_pnl_val': realtime_pnl * self.point_value,
            }

        sessions = {}
        for s in ['morning', 'afternoon', 'night']:
            sd = self.session_mgr.get(s)
            if sd and sd['initialized']:
                sessions[s] = {
                    'open': sd['open'],
                    'high': sd['high'],
                    'low': sd['low'],
                    'close': sd['close'],
                    'range': sd['high'] - sd['low'],
                    'initialized': True,
                }
            else:
                sessions[s] = {'initialized': False}

        ai_sig, ai_conf, ai_tp, ai_sl = self.ai_strategy.get_signal()

        now_dt = datetime.datetime.now()
        cutoff = now_dt - datetime.timedelta(hours=1)
        used_mse = len([t for t in self.multi_signal_engine._hour_bucket if t >= cutoff])

        cooldown_secs = self.cooldown_mgr.remaining_seconds() if self.cooldown_mgr.is_cooling() else 0

        fifty_info = self.fifty_point_analyzer.get_display_info()
        bias, bias_prob = self.fifty_point_analyzer.next_50_bias()

        us_snap = self.us_market.get_snapshot()

        day_range = 0
        if self.day_high > 0:
            day_range = self.day_high - self.day_low
        night_range = 0
        if self.night_high > 0:
            night_range = self.night_high - self.night_low

        remaining = 0
        if sess_data and sess_data['initialized'] and data.get('price', 0) > 0:
            remaining = max(sess_data['high'] - data['price'], data['price'] - sess_data['low'])

        return {
            'timestamp': now.strftime("%H:%M:%S"),
            'price': data.get('price', 0),
            'change': data.get('change', 0),
            'volume': data.get('volume', 0),
            'connected': self.data_engine.connected,
            'current_session': current_sess,
            'point_value': self.point_value,
            'sessions': sessions,
            'accounts': accounts,
            'ai': {
                'enabled': self.ai_enabled,
                'signal': ai_sig,
                'confidence': round(ai_conf, 2),
                'tp': ai_tp,
                'sl': ai_sl,
            },
            'mse': {
                'enabled': self.multi_signal_engine.enabled,
                'signal': self.multi_signal_engine.current_signal,
                'confidence': round(self.multi_signal_engine.current_confidence, 2),
                'source': self.multi_signal_engine.signal_source,
                'max_per_hour': self.multi_signal_engine.max_per_hour,
                'used_this_hour': used_mse,
                'trade_count_today': self.mse_trade_count_today,
            },
            'risk': {
                'cooldown_active': self.cooldown_mgr.is_cooling(),
                'cooldown_remaining': cooldown_secs,
                'risk_guard_triggered': self.risk_guard.triggered,
                'max_daily_loss': abs(self.risk_guard.max_daily_loss_pts),
            },
            'fifty_point': {
                'streak': fifty_info.get('streak_txt', '--'),
                'next50': fifty_info.get('next50', '--'),
                'confidence': fifty_info.get('confidence', '--'),
                'total50': fifty_info.get('total50', 0),
                'total100': fifty_info.get('total100', 0),
                'fifty_to_100': fifty_info.get('fifty_to_100', 0),
                'last10': fifty_info.get('last10', '--'),
                'bias': bias,
                'bias_prob': bias_prob,
                'continuation_prob': round(self.fifty_point_analyzer.continuation_probability() * 100),
            },
            'enhanced_mse': self.enhanced_mse.get_status(),
            'close_prices': {
                'morning': self.morning_close_price,
                'afternoon': self.afternoon_close_price,
                'yesterday': self.yesterday_close,
                'night': self.night_close_price,
            },
            'ranges': {
                'day_high': self.day_high,
                'day_low': self.day_low,
                'day_range': day_range,
                'night_high': self.night_high,
                'night_low': self.night_low,
                'night_range': night_range,
                'remaining': remaining,
            },
            'us_market': us_snap,
            'history_price': list(self.history_price),
            'history_50': [{'level': l, 'dir': d} for l, d in self.history_50],
            'history_100': [{'level': l, 'dir': d} for l, d in self.history_100],
            'trade_log': list(self.trade_log)[-50:],
            'pending_orders': {
                'buy': self.pending_buy_order,
                'sell': self.pending_sell_order,
            },
            'manual_tp': self.manual_tp_value,
            'manual_sl': self.manual_sl_value,
            # 跨世代预测
            'dao_prediction': self.dao_predictor.get_analysis_for_ui() if hasattr(self, 'dao_predictor') and self.dao_predictor else None
        }

    def manual_open(self, direction):
        return self._manual_open(direction)

    def manual_close(self):
        return self._manual_close()

    def set_manual_tp_sl(self, tp, sl):
        self.manual_tp_value = tp
        self.manual_sl_value = sl
        self._save_state()

    def set_pending_order(self, direction, dist):
        current_sess = self.session_mgr.current_session
        if not current_sess:
            return False, "無時段"
        if self.positions['human']['pos'] != 0:
            return False, "已有持倉"
        sess_data = self.session_mgr.get(current_sess)
        if not sess_data or not sess_data['initialized']:
            return False, "時段未初始化"
        if direction == 1:
            base = sess_data['high']
            target = base - dist
            self.pending_buy_order = {'price': target, 'base': base, 'dist': dist}
            return True, f"買入掛單 @ {target:.0f}"
        else:
            base = sess_data['low']
            target = base + dist
            self.pending_sell_order = {'price': target, 'base': base, 'dist': dist}
            return True, f"賣出掛單 @ {target:.0f}"

    def cancel_pending(self, direction=None):
        if direction is None:
            self.pending_buy_order = None
            self.pending_sell_order = None
        elif direction == 1:
            self.pending_buy_order = None
        elif direction == -1:
            self.pending_sell_order = None
        return True, "已取消"

    def apply_mse_params(self, max_per_hour, cooldown_min, guard_pts):
        self.multi_signal_engine.max_per_hour = max_per_hour
        self.cooldown_mgr.cooldown_minutes = cooldown_min
        self.risk_guard.max_daily_loss_pts = -abs(guard_pts)
        self.state['mse_max_per_hour'] = max_per_hour
        self.state['cooldown_minutes'] = cooldown_min
        self.state['max_daily_loss_pts'] = -abs(guard_pts)
        self._save_state()
        return True, f"MSE 參數已更新: {max_per_hour}/{cooldown_min}/{guard_pts}"

    def reset_risk_guard(self):
        self.risk_guard.reset()
        self._save_state()
        return True, "熔斷已重置"

    def toggle_mse(self, enabled):
        self.multi_signal_engine.enabled = enabled
        self._save_state()
        return True, f"MSE {'已啟用' if enabled else '已停用'}"

    def toggle_enhanced_mse(self, enabled):
        self.enhanced_mse.enhanced_enabled = enabled
        return True, f"增強 MSE {'已啟用' if enabled else '已停用'}"

    def toggle_ai(self, enabled):
        self.ai_enabled = enabled
        self._save_state()
        return True, f"AI {'已啟用' if enabled else '已停用'}"

    def toggle_mech(self, key, enabled):
        """机械策略已移除，此函数保留用于兼容性"""
        return False, "机械策略已移除"

    def train_ml(self):
        result = self.enhanced_mse.train_ml()
        if result:
            return True, f"ML 訓練完成: {self.enhanced_mse.ml.train_sample_count} 樣本, 準確率 {self.enhanced_mse.ml.accuracy*100:.0f}%"
        return False, "ML 訓練失敗 (數據不足)"

    def reset_account(self, account):
        if account in self.positions:
            self.positions[account] = {'pos': 0, 'entry': 0, 'tp': 0, 'sl': 0, 'open_time': None}
        self.state[f'{account}_balance'] = DEFAULT_BALANCE
        self.state[f'{account}_today_pnl'] = 0
        self.state[f'{account}_total_pnl'] = 0
        self.state[f'{account}_today_wins'] = 0
        self.state[f'{account}_today_losses'] = 0
        self.state[f'{account}_total_wins'] = 0
        self.state[f'{account}_total_losses'] = 0
        if account == 'ai':
            self.ai_strategy.reset_all_counters()
        self._save_state()
        return True, f"{account} 已重置"

    def force_close_account(self, account):
        self._force_close_account(account)
        return True, f"{account} 已強制平倉"

    def shutdown(self):
        self.running = False
        self.data_engine.stop()
        self.us_market.stop()
        self._save_state()
