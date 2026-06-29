#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HSI Trading Engine - Core Business Logic (tkinter-free)
All strategy classes extracted from hsi.5.1.py, unchanged logic.
"""

import datetime
import threading
import time
import requests
import json
import os
import csv
import queue
from collections import deque
from bs4 import BeautifulSoup
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

DEFAULT_BALANCE = 100000


class EmailNotifier:
    def __init__(self, working_dir=None):
        if working_dir is None:
            working_dir = os.path.dirname(os.path.abspath(__file__))
        self.working_dir = working_dir
        self.sender = "geminihui8126@gmail.com"
        self.password = "baar mqyy ebxv eack"
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 587
        self.recipients = self._load_recipients()
        self.enabled = True

    def _load_recipients(self):
        recipients_file = os.path.join(self.working_dir, "email_recipients.json")
        if os.path.exists(recipients_file):
            try:
                with open(recipients_file, 'r') as f:
                    recipients = json.load(f)
                if isinstance(recipients, list):
                    return recipients
            except Exception as e:
                print(f"Warning: load recipients failed: {e}")
        return [self.sender]

    def send_notification(self, subject, content):
        if not self.enabled or not self.recipients:
            return

        def _send():
            try:
                msg = MIMEMultipart()
                msg['From'] = self.sender
                msg['To'] = ", ".join(self.recipients)
                msg['Subject'] = f"PHOENIX: {subject}"
                msg.attach(MIMEText(content, 'plain', 'utf-8'))
                with smtplib.SMTP(self.smtp_server, self.smtp_port) as s:
                    s.starttls()
                    s.login(self.sender, self.password)
                    s.send_message(msg)
                print(f"Email sent: {subject}")
            except Exception as e:
                print(f"Email send failed: {e}")

        threading.Thread(target=_send, daemon=True).start()


class LastTradingDayResolver:
    HK_HOLIDAYS_2026 = [
        "2026-01-01", "2026-02-17", "2026-02-18", "2026-02-19",
        "2026-04-03", "2026-04-06", "2026-04-07", "2026-05-01",
        "2026-05-06", "2026-06-09", "2026-07-01", "2026-10-01",
        "2026-10-02", "2026-10-26", "2026-12-25", "2026-12-28",
    ]

    @classmethod
    def is_business_day(cls, date):
        if date.weekday() >= 5:
            return False
        return date.strftime("%Y-%m-%d") not in cls.HK_HOLIDAYS_2026

    @classmethod
    def get_last_trading_day(cls, year, month):
        if month == 12:
            last_day = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            last_day = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
        business_days = []
        current = last_day
        while len(business_days) < 2 and current >= datetime.date(year, month, 1):
            if cls.is_business_day(current):
                business_days.append(current)
            current -= datetime.timedelta(days=1)
        if len(business_days) >= 2:
            return business_days[1]
        return None


class ContractMonthManager:
    def __init__(self):
        self.current_month = None
        self.last_trading_day = None
        self.has_rolled_over_today = False
        self.rollover_time = datetime.time(13, 0, 0)
        self._update_current_month()

    def _update_current_month(self):
        now = datetime.datetime.now()
        self.current_month = now.month

    def update(self):
        now = datetime.datetime.now()
        self.last_trading_day = LastTradingDayResolver.get_last_trading_day(now.year, now.month)
        is_rollover_day = (self.last_trading_day == now.date())
        is_afternoon = now.time() >= self.rollover_time

        if is_rollover_day:
            if is_afternoon and not self.has_rolled_over_today:
                self.current_month = now.month + 1 if now.month < 12 else 1
                self.has_rolled_over_today = True
                return self.current_month, True, True
            elif not is_afternoon:
                self.current_month = now.month
                return self.current_month, True, False
        else:
            self.has_rolled_over_today = False
            self.current_month = now.month
        return self.current_month, False, False

    def get_current_contract_symbol(self):
        month_code = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z'][self.current_month - 1]
        year_code = str(datetime.datetime.now().year)[-2:]
        return f"HSI{month_code}{year_code}"


class DataEngine:
    def __init__(self):
        self.base_url = "https://www.aastocks.com/en/stocks/market/bmpfutures.aspx"
        self.headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        self.latest_data = {"price": 0, "change": 0, "high": 0, "low": 0, "volume": 0, "open": 0}
        self.running = True
        self.connected = False
        self.interval = 2.0
        self.data_lock = threading.Lock()
        self.market_queue = queue.Queue(maxsize=100)
        self.error_count = 0
        self.contract_mgr = ContractMonthManager()
        self.current_symbol = None

    def stop(self):
        self.running = False

    def fetch_data(self):
        while self.running:
            start = time.time()
            try:
                self.contract_mgr.update()
                self.current_symbol = self.contract_mgr.get_current_contract_symbol()
                resp = requests.get(self.base_url, headers=self.headers, timeout=10)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, 'html.parser')
                tables = soup.find_all('table')
                found = False
                for table in tables:
                    rows = table.find_all('tr')
                    if len(rows) < 2 or 'Last' not in str(rows[0]):
                        continue
                    for row in rows[1:]:
                        cells = row.find_all(['td', 'th'])
                        if len(cells) >= 9 and 'HANG SENG INDEX' in cells[0].get_text(strip=True).upper():
                            last = float(cells[1].get_text(strip=True).replace(',', ''))
                            change = float(cells[2].get_text(strip=True).replace(',', ''))
                            vol = cells[5].get_text(strip=True).replace(',', '')
                            open_p = cells[6].get_text(strip=True).replace(',', '')
                            range_str = cells[7].get_text(strip=True)
                            if '-' in range_str:
                                low_s, high_s = range_str.split('-')
                                high = float(high_s.replace(',', ''))
                                low = float(low_s.replace(',', ''))
                            else:
                                high = low = last
                            data = {"price": last, "change": change, "high": high, "low": low,
                                    "volume": int(vol) if vol.isdigit() else 0,
                                    "open": float(open_p) if open_p.replace('.', '').isdigit() else last}
                            with self.data_lock:
                                self.latest_data = data
                            try:
                                self.market_queue.put_nowait(data)
                            except queue.Full:
                                pass
                            self.connected = True
                            self.error_count = 0
                            found = True
                            break
                    if found:
                        break
            except Exception:
                self.connected = False
                self.error_count += 1
            sleep_time = self.interval if self.error_count < 5 else self.interval * 3
            time.sleep(max(0.1, sleep_time - (time.time() - start)))


class TripleSessionManager:
    SESSIONS = ['morning', 'afternoon', 'night']
    START_TIMES = {
        'morning': datetime.time(9, 15),
        'afternoon': datetime.time(13, 0),
        'night': datetime.time(17, 15)
    }
    END_TIMES = {
        'morning': datetime.time(12, 0),
        'afternoon': datetime.time(16, 30),
        'night': datetime.time(3, 0)
    }

    def __init__(self, state):
        self.state = state
        self.current_session = None
        self.sessions = {}
        for s in self.SESSIONS:
            open_price = state.get(f'{s}_open', 0)
            high_price = state.get(f'{s}_high', 0)
            low_price = state.get(f'{s}_low', 0)
            close_price = state.get(f'{s}_close', 0)
            initialized = state.get(f'{s}_initialized', False)
            date_str = state.get(f'{s}_date')
            saved_date = datetime.date.fromisoformat(date_str) if date_str else None
            if s == 'night':
                start_date_str = state.get('night_start_date')
                saved_start_date = datetime.date.fromisoformat(start_date_str) if start_date_str else None
            else:
                saved_start_date = None
            self.sessions[s] = {
                'open': open_price,
                'high': high_price,
                'low': low_price,
                'close': close_price,
                'initialized': initialized,
                'date': saved_date,
                'start_date': saved_start_date if s == 'night' else None,
                'contract_month': state.get(f'{s}_contract_month', None)
            }
        self.contract_mgr = ContractMonthManager()

    def _get_session(self, now):
        t = now.time()
        if t >= self.START_TIMES['night'] or t <= self.END_TIMES['night']:
            return 'night'
        if self.START_TIMES['morning'] <= t <= self.END_TIMES['morning']:
            return 'morning'
        if self.START_TIMES['afternoon'] <= t <= self.END_TIMES['afternoon']:
            return 'afternoon'
        return None

    def _get_night_effective_date(self, now):
        if now.time() >= self.START_TIMES['night']:
            return now.date()
        else:
            return now.date() - datetime.timedelta(days=1)

    def update(self, price_data):
        now = datetime.datetime.now()
        sess = self._get_session(now)
        if sess is None:
            self.current_session = None
            return

        sd = self.sessions[sess]
        current_month, is_rollover, is_afternoon_rollover = self.contract_mgr.update()

        if sess == 'night':
            effective_date = self._get_night_effective_date(now)
        else:
            effective_date = now.date()

        if sess != self.current_session:
            is_new = False
            if sess == 'night':
                if sd.get('start_date') != effective_date or not sd['initialized']:
                    is_new = True
            else:
                if sd['date'] != effective_date or not sd['initialized']:
                    is_new = True
            if is_afternoon_rollover and sess == 'afternoon':
                is_new = True
            if is_new:
                sd['open'] = price_data['price']
                sd['high'] = price_data['price']
                sd['low'] = price_data['price']
                sd['close'] = price_data['price']
                sd['initialized'] = True
                if sess == 'night':
                    sd['start_date'] = effective_date
                else:
                    sd['date'] = effective_date
                sd['contract_month'] = current_month
            else:
                sd['close'] = price_data['price']
            self.current_session = sess
        else:
            if sd['initialized']:
                sd['high'] = max(sd['high'], price_data['price'])
                sd['low'] = min(sd['low'], price_data['price']) if sd['low'] > 0 else price_data['price']
                sd['close'] = price_data['price']
            else:
                sd['open'] = sd['high'] = sd['low'] = sd['close'] = price_data['price']
                sd['initialized'] = True
                if sess == 'night':
                    sd['start_date'] = effective_date
                else:
                    sd['date'] = effective_date
                sd['contract_month'] = current_month

    def get(self, name):
        return self.sessions.get(name)

    def get_effective_date(self, session_name):
        sd = self.sessions.get(session_name)
        if not sd or not sd.get('initialized'):
            return None
        if session_name == 'night':
            return sd.get('start_date')
        else:
            return sd.get('date')

    def save_to_state(self, state):
        for s in self.SESSIONS:
            sd = self.sessions[s]
            state[f'{s}_open'] = sd['open']
            state[f'{s}_high'] = sd['high']
            state[f'{s}_low'] = sd['low']
            state[f'{s}_close'] = sd['close']
            state[f'{s}_initialized'] = sd['initialized']
            state[f'{s}_contract_month'] = sd.get('contract_month')
            if s == 'night':
                if sd.get('start_date'):
                    state['night_start_date'] = sd['start_date'].isoformat()
                else:
                    state.pop('night_start_date', None)
            else:
                if sd.get('date'):
                    state[f'{s}_date'] = sd['date'].isoformat()
                else:
                    state.pop(f'{s}_date', None)


class MultiSignalEngine:
    def __init__(self, max_per_hour=3):
        self.max_per_hour = max_per_hour
        self.enabled = True
        self._hour_bucket = []
        self.current_signal = None
        self.current_confidence = 0.0
        self.current_tp = 0
        self.current_sl = 0
        self.signal_source = ""

    def scan(self, price, sess_data, ai_strategy):
        if not self.enabled or not sess_data or not sess_data.get('initialized'):
            self.current_signal = None
            return

        hi = sess_data.get('high', price)
        lo = sess_data.get('low', price)
        op = sess_data.get('open', price)
        rng = max(hi - lo, 1)

        signals = []

        breakout_threshold = 30
        if price > hi - breakout_threshold and rng >= 100:
            conf = min((hi - lo) / 300.0, 1.0)
            tp_pts = max(30, int(rng * 0.25))
            sl_pts = max(30, int(rng * 0.15))
            signals.append(('buy', conf, tp_pts, sl_pts, '突破向上'))
        elif price < lo + breakout_threshold and rng >= 100:
            conf = min((hi - lo) / 300.0, 1.0)
            tp_pts = max(30, int(rng * 0.25))
            sl_pts = max(30, int(rng * 0.15))
            signals.append(('sell', conf, tp_pts, sl_pts, '突破向下'))

        session_mid = (hi + lo) / 2.0
        deviation = price - op
        if abs(deviation) >= rng * 0.35 and rng >= 80:
            if deviation > 0:
                conf = min(abs(deviation) / 200.0, 0.8)
                tp_pts = max(30, int(abs(deviation) * 0.5))
                sl_pts = max(30, int(abs(deviation) * 0.3))
                signals.append(('sell', conf, tp_pts, sl_pts, '回歸做空'))
            else:
                conf = min(abs(deviation) / 200.0, 0.8)
                tp_pts = max(30, int(abs(deviation) * 0.5))
                sl_pts = max(30, int(abs(deviation) * 0.3))
                signals.append(('buy', conf, tp_pts, sl_pts, '回歸做多'))

        ai_sig, ai_conf, ai_tp, ai_sl = ai_strategy.get_signal()
        if ai_sig and ai_conf >= 0.45:
            signals.append((ai_sig, ai_conf * 0.9, ai_tp, ai_sl, f'AI空間({ai_conf:.2f})'))

        if not signals:
            self.current_signal = None
            self.current_confidence = 0
            self.current_tp = 0
            self.current_sl = 0
            return

        best = max(signals, key=lambda x: x[1])
        self.current_signal = best[0]
        self.current_confidence = best[1]
        self.current_tp = best[2]
        self.current_sl = best[3]
        self.signal_source = best[4]

    def can_fire(self):
        now = datetime.datetime.now()
        cutoff = now - datetime.timedelta(hours=1)
        recent = [t for t in self._hour_bucket if t >= cutoff]
        return len(recent) < self.max_per_hour

    def record_trade(self):
        self._hour_bucket.append(datetime.datetime.now())
        cutoff = datetime.datetime.now() - datetime.timedelta(hours=1)
        self._hour_bucket = [t for t in self._hour_bucket if t >= cutoff]

    def get_state(self):
        return {
            'max_per_hour': self.max_per_hour,
            'enabled': self.enabled,
            'hour_bucket': [t.isoformat() for t in self._hour_bucket]
        }

    def restore_state(self, saved):
        if not saved:
            return
        self.max_per_hour = saved.get('max_per_hour', 3)
        self.enabled = saved.get('enabled', True)
        bucket_strs = saved.get('hour_bucket', [])
        self._hour_bucket = []
        for ts in bucket_strs:
            try:
                self._hour_bucket.append(datetime.datetime.fromisoformat(ts))
            except Exception:
                pass


class CooldownManager:
    def __init__(self, cooldown_minutes=15):
        self.cooldown_minutes = cooldown_minutes
        self.cooldown_until = None
        self.last_loss_pnl = 0

    def trigger(self, pnl_pts=0, hold_seconds=None):
        if hold_seconds is not None:
            if hold_seconds < 60:
                cd = 15
            elif hold_seconds < 180:
                cd = 10
            else:
                cd = 5
        else:
            cd = self.cooldown_minutes
        self.cooldown_until = datetime.datetime.now() + datetime.timedelta(minutes=cd)
        self.last_loss_pnl = pnl_pts

    def is_cooling(self):
        if self.cooldown_until is None:
            return False
        return datetime.datetime.now() < self.cooldown_until

    def remaining_seconds(self):
        if self.cooldown_until is None:
            return 0
        secs = int((self.cooldown_until - datetime.datetime.now()).total_seconds())
        if secs <= 0:
            self.cooldown_until = None
            return 0
        return secs

    def get_state(self):
        return {
            'cooldown_minutes': self.cooldown_minutes,
            'cooldown_until': self.cooldown_until.isoformat() if self.cooldown_until else None,
        }

    def restore_state(self, saved):
        if not saved:
            return
        self.cooldown_minutes = saved.get('cooldown_minutes', 15)
        cu = saved.get('cooldown_until')
        if cu:
            try:
                self.cooldown_until = datetime.datetime.fromisoformat(cu)
            except Exception:
                self.cooldown_until = None


class DailyRiskGuard:
    def __init__(self, max_daily_loss_pts=-3000):
        self.max_daily_loss_pts = max_daily_loss_pts
        self.triggered = False
        self.triggered_at = None
        self.last_check_date = None

    def check(self, today_total_pnl_pts):
        today = datetime.date.today()
        if self.last_check_date != today:
            self.triggered = False
            self.triggered_at = None
            self.last_check_date = today
        if not self.triggered and today_total_pnl_pts <= self.max_daily_loss_pts:
            self.triggered = True
            self.triggered_at = datetime.datetime.now()
        return self.triggered

    def reset(self):
        self.triggered = False
        self.triggered_at = None

    def get_state(self):
        return {
            'max_daily_loss_pts': self.max_daily_loss_pts,
            'triggered': self.triggered,
            'triggered_at': self.triggered_at.isoformat() if self.triggered_at else None,
        }

    def restore_state(self, saved):
        if not saved:
            return
        self.max_daily_loss_pts = saved.get('max_daily_loss_pts', -3000)
        self.triggered = saved.get('triggered', False)
        ta = saved.get('triggered_at')
        if ta:
            try:
                self.triggered_at = datetime.datetime.fromisoformat(ta)
            except Exception:
                self.triggered_at = None


class AIStrategy:
    def __init__(self, notifier, fixed_sl=50):
        self.name = "AI"
        self.enabled = True
        self.notifier = notifier
        self.current_signal = None
        self.confidence = 0.0
        self.dynamic_tp = 0
        self.fixed_sl = fixed_sl

        self.sessions = ['morning', 'afternoon', 'night']
        self.states = {}
        for s in self.sessions:
            self.states[s] = {
                'trades': 0,
                'last_date': None,
            }

    def set_fixed_sl(self, sl):
        self.fixed_sl = sl

    def _reset_if_new_date(self, sess, session_mgr):
        sd = self.states[sess]
        effective_date = session_mgr.get_effective_date(sess)
        if effective_date is None:
            return
        if sd['last_date'] != effective_date:
            sd['trades'] = 0
            sd['last_date'] = effective_date

    def _can_trade(self, current_sess, session_mgr):
        if current_sess not in self.sessions:
            return False
        self._reset_if_new_date(current_sess, session_mgr)
        return self.states[current_sess]['trades'] < 1

    def update(self, price_data, session_mgr):
        current_sess = session_mgr.current_session
        if not current_sess:
            self.current_signal = None
            self.confidence = 0
            return
        sess_data = session_mgr.get(current_sess)
        if not sess_data or not sess_data['initialized']:
            self.current_signal = None
            self.confidence = 0
            return
        if not self._can_trade(current_sess, session_mgr):
            self.current_signal = None
            return

        price = price_data['price']
        high = sess_data['high']
        low = sess_data['low']

        remaining_long = high - price
        remaining_short = price - low
        if max(remaining_long, remaining_short) >= 30:
            if remaining_long >= remaining_short:
                self.current_signal = 'buy'
                self.confidence = min(remaining_long / 300.0, 1.0)
                self.dynamic_tp = max(30, remaining_long)
            else:
                self.current_signal = 'sell'
                self.confidence = min(remaining_short / 300.0, 1.0)
                self.dynamic_tp = max(30, remaining_short)
            return
        self.current_signal = None
        self.confidence = 0

    def record_trade(self, current_sess, session_mgr):
        if current_sess in self.sessions:
            self._reset_if_new_date(current_sess, session_mgr)
            self.states[current_sess]['trades'] += 1

    def get_signal(self):
        if not self.enabled:
            return None, 0, 0, 0
        return self.current_signal, self.confidence, self.dynamic_tp, self.fixed_sl

    def reset_all_counters(self):
        for s in self.sessions:
            self.states[s]['trades'] = 0
            self.states[s]['last_date'] = None

    def get_state(self):
        state = {}
        for s in self.sessions:
            sd = self.states[s]
            state[f'{s}_trades'] = sd['trades']
            state[f'{s}_last_date'] = sd['last_date'].isoformat() if sd['last_date'] else None
        return state

    def restore_state(self, saved_state):
        if not saved_state:
            return
        for s in self.sessions:
            sd = self.states[s]
            sd['trades'] = saved_state.get(f'{s}_trades', 0)
            last_str = saved_state.get(f'{s}_last_date')
            if last_str:
                sd['last_date'] = datetime.date.fromisoformat(last_str)
            else:
                sd['last_date'] = None


class USMarketDataEngine:
    SYMBOLS = ['^DJI', '^IXIC', '^GSPC']
    LABEL_MAP = {
        '^DJI': 'dji',
        '^IXIC': 'ixic',
        '^GSPC': 'gspc',
    }

    def __init__(self, interval=60):
        self.interval = interval
        self.running = True
        self.lock = threading.Lock()
        self.latest = {}
        for s in self.SYMBOLS:
            self.latest[s] = {
                'price': '--',
                'change': 'N/A',
                'change_percent': 'N/A',
                'last_update': None,
            }
        self.errors = 0

    def stop(self):
        self.running = False

    def _fetch_once(self):
        base = 'https://query1.finance.yahoo.com/v8/finance/chart/'
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
        }
        updated = 0
        for symbol in self.SYMBOLS:
            try:
                resp = requests.get(base + symbol, headers=headers, timeout=15)
                resp.raise_for_status()
                data = resp.json()
                result = data['chart']['result'][0]
                meta = result['meta']
                price = meta.get('regularMarketPrice')
                prev = meta.get('previousClose', price)
                if price is None or prev is None:
                    continue
                price = round(float(price), 2)
                prev = round(float(prev), 2)
                change = round(price - prev, 2)
                pct = round((change / prev) * 100, 2) if prev != 0 else 0.0
                now_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with self.lock:
                    self.latest[symbol] = {
                        'price': price,
                        'change': f"{change:+.2f}",
                        'change_percent': f"{pct:+.2f}%",
                        'last_update': now_str,
                    }
                self.errors = 0
                updated += 1
            except Exception:
                self.errors += 1
                continue
        return updated

    def fetch_loop(self):
        while self.running:
            updated = self._fetch_once()
            if updated == 0 and self.errors >= 3:
                time.sleep(min(self.interval * 3, 600))
            else:
                time.sleep(self.interval)

    def get_snapshot(self):
        with self.lock:
            raw = dict(self.latest)
        out = {}
        for sym, raw_data in raw.items():
            key = self.LABEL_MAP.get(sym, sym)
            out[key] = raw_data
        return out

    def is_display_ready(self):
        with self.lock:
            return any(v['price'] != '--' for v in self.latest.values())


class FiftyPointAnalyzer:
    def __init__(self, maxlen=80):
        self.steps = deque(maxlen=maxlen)
        self.consecutive = {'up': 0, 'down': 0}
        self.current_dir = None
        self.total_50 = 0
        self.total_100 = 0
        self.fifty_to_100 = 0
        self._last = None
        self.session_snapshots = {'morning': {}, 'afternoon': {}, 'night': {}}

    def reset(self):
        self.steps.clear()
        self.consecutive = {'up': 0, 'down': 0}
        self.current_dir = None
        self.total_50 = 0
        self.total_100 = 0
        self.fifty_to_100 = 0
        self._last = None

    def record(self, direction: str):
        if direction not in ('up', 'down'):
            return
        self.steps.append(direction)
        self.total_50 += 1
        if self.current_dir == direction:
            self.consecutive[direction] += 1
        else:
            self.current_dir = direction
            self.consecutive = {'up': 0 if direction != 'up' else 1,
                                'down': 0 if direction != 'down' else 1}
        if len(self.steps) >= 2 and self.steps[-1] == self.steps[-2]:
            self.total_100 += 1
            self.fifty_to_100 += 1
        else:
            if len(self.steps) >= 2:
                self.fifty_to_100 = 0

    def current_consecutive(self):
        if not self.current_dir:
            return 0, ''
        return self.consecutive.get(self.current_dir, 0), self.current_dir

    def continuation_probability(self):
        if len(self.steps) < 4:
            return 0.0
        hist = self.steps
        total = 0
        hits = 0
        i = len(hist) - 1
        while i > 0:
            if hist[i] != hist[i - 1]:
                nxt = 1
                j = i + 1
                while j < len(hist) and hist[j] == hist[i]:
                    nxt += 1
                    j += 1
                total += 1
                if nxt >= 2:
                    hits += 1
                i -= 1
            else:
                i -= 1
        return (hits / total) if total > 0 else 0.0

    def next_50_bias(self):
        count, direction = self.current_consecutive()
        if count == 0 or not direction:
            return 'neutral', 0.5
        cp = self.continuation_probability()
        if count >= 2:
            return 'reverse', round(1 - cp, 2)
        return 'continue', round(cp, 2)

    def get_last_n(self, n=10):
        return list(self.steps)[-n:]

    def get_display_info(self):
        return {
            'streak_txt': self._streak_txt(),
            'next50': self._next_50_hint(),
            'confidence': self._latest_confidence(),
            'total50': self.total_50,
            'last10': self._last10(),
            'total100': self.total_100,
            'fifty_to_100': self.fifty_to_100,
        }

    def _streak_txt(self):
        if self.current_dir is None:
            return '--'
        val = self.consecutive.get(self.current_dir, 0)
        return f"{val}段 ({'升50' if self.current_dir == 'up' else '跌50'})"

    def _next_50_hint(self):
        if self.current_dir is None or len(self.steps) < 2:
            return '--'
        last2 = list(self.steps)[-2:]
        pattern = '連續' if last2[0] == last2[1] else '交替'
        if pattern == '連續':
            return '延續' + ('升50' if self.current_dir == 'up' else '跌50')
        return '反轉' + ('跌50' if self.current_dir == 'up' else '升50')

    def _latest_confidence(self):
        if not self.steps:
            return '--'
        total = self.total_50
        ups = sum(1 for d in self.steps if d == 'up')
        downs = total - ups
        prob = max(ups, downs) / total if total else 0
        return f"{prob*100:.0f}%"

    def _last10(self):
        if not self.steps:
            return '--'
        last = list(self.steps)[-10:]
        return ''.join('升' if d == 'up' else '跌' for d in last)

    def get_realtime_prediction(self, last_price=None):
        if not self.steps or last_price is None or self._last is None:
            return '--'
        diff = last_price - self._last
        if abs(diff) < 5:
            return '觀察中'
        if diff > 0:
            return '傾向升50' if self.current_dir == 'up' else '傾向跌50'
        return '傾向跌50' if self.current_dir == 'up' else '傾向升50'

    def _core_snapshot(self):
        return {
            'steps': list(self.steps),
            'total_50': self.total_50,
            'total_100': self.total_100,
            'fifty_to_100': self.fifty_to_100,
            'current_dir': self.current_dir,
            'consecutive': self.consecutive,
        }

    def save_session_snapshot(self, sess):
        if sess in ('morning', 'afternoon', 'night'):
            self.session_snapshots[sess] = self._core_snapshot()

    def get_session_summary(self, sess):
        snap = self.session_snapshots.get(sess, {})
        if not snap:
            return None
        steps = snap.get('steps', [])
        total_50 = snap.get('total_50', 0)
        total_100 = snap.get('total_100', 0)
        last10 = ''.join('升' if d == 'up' else '跌' for d in steps[-10:]) if steps else '--'
        return {
            'total_50': total_50,
            'total_100': total_100,
            'last10': last10,
        }

    def get_state(self):
        state = self._core_snapshot()
        state['session_snapshots'] = self.session_snapshots
        return state

    def restore_state(self, saved):
        if not saved:
            return
        self.steps = deque(saved.get('steps', []), maxlen=self.steps.maxlen)
        self.total_50 = saved.get('total_50', 0)
        self.total_100 = saved.get('total_100', 0)
        self.fifty_to_100 = saved.get('fifty_to_100', 0)
        self.current_dir = saved.get('current_dir')
        self.consecutive = saved.get('consecutive', {'up': 0, 'down': 0})
        self.session_snapshots = saved.get('session_snapshots', {'morning': {}, 'afternoon': {}, 'night': {}})
        if self.steps:
            self._last = self.steps[-1]
            self.current_dir = self.steps[-1]
            c = 0
            for d in reversed(self.steps):
                if d == self.current_dir:
                    c += 1
                else:
                    break
            self.consecutive = {'up': c if self.current_dir == 'up' else 0,
                                'down': c if self.current_dir == 'down' else 0}
