#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HSI Trading System - Flask Web Server
Serves the web UI and WebSocket real-time data.
Run: python app.py  then open http://localhost:5000
"""

import os
import sys
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO
import threading

# Ensure we can find local modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from trading_core import TradingCore

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hsi-trading-v17.5'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

working_dir = os.path.dirname(os.path.abspath(__file__))
core = TradingCore(working_dir=working_dir)


def on_state(state):
    try:
        socketio.emit('state_update', state, namespace='/')
    except Exception as e:
        pass

core.set_state_callback(on_state)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/state')
def api_state():
    return jsonify(core.get_full_state())


@app.route('/api/manual_open', methods=['POST'])
def api_manual_open():
    data = request.json
    direction = data.get('direction', 1)
    ok, msg = core.manual_open(direction)
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/manual_close', methods=['POST'])
def api_manual_close():
    ok, msg = core.manual_close()
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/set_tp_sl', methods=['POST'])
def api_set_tp_sl():
    data = request.json
    tp = data.get('tp', 50)
    sl = data.get('sl', 50)
    core.set_manual_tp_sl(float(tp), float(sl))
    return jsonify({'ok': True, 'msg': f'止盈={tp} 止損={sl}'})


@app.route('/api/pending_order', methods=['POST'])
def api_pending_order():
    data = request.json
    direction = data.get('direction', 1)
    dist = float(data.get('dist', 40))
    ok, msg = core.set_pending_order(direction, dist)
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/cancel_pending', methods=['POST'])
def api_cancel_pending():
    data = request.json
    direction = data.get('direction')
    ok, msg = core.cancel_pending(direction)
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/apply_mse_params', methods=['POST'])
def api_apply_mse_params():
    data = request.json
    ok, msg = core.apply_mse_params(
        int(data.get('max_per_hour', 3)),
        int(data.get('cooldown', 15)),
        int(data.get('guard', 3000))
    )
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/reset_risk_guard', methods=['POST'])
def api_reset_risk_guard():
    ok, msg = core.reset_risk_guard()
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/toggle_mse', methods=['POST'])
def api_toggle_mse():
    data = request.json
    ok, msg = core.toggle_mse(data.get('enabled', True))
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/toggle_enhanced_mse', methods=['POST'])
def api_toggle_enhanced_mse():
    data = request.json
    ok, msg = core.toggle_enhanced_mse(data.get('enabled', True))
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/toggle_ai', methods=['POST'])
def api_toggle_ai():
    data = request.json
    ok, msg = core.toggle_ai(data.get('enabled', True))
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/toggle_mech', methods=['POST'])
def api_toggle_mech():
    data = request.json
    key = data.get('key')
    enabled = data.get('enabled', True)
    # 保留API端点以兼容前端，但不再执行任何操作
    return jsonify({'ok': True, 'msg': '机械策略已移除'})


@app.route('/api/toggle_dao', methods=['POST'])
def api_toggle_dao():
    """切换跨世代预测系统"""
    if hasattr(core, 'dao_predictor') and core.dao_predictor:
        enabled = core.dao_predictor.toggle()
        return jsonify({'ok': True, 'enabled': enabled})
    else:
        return jsonify({'ok': False, 'msg': '跨世代预测系统未加载'})


@app.route('/api/dao_analysis', methods=['GET'])
def api_dao_analysis():
    """获取跨世代预测分析结果"""
    if hasattr(core, 'dao_predictor') and core.dao_predictor:
        analysis = core.dao_predictor.get_analysis_for_ui()
        return jsonify({'ok': True, 'analysis': analysis})
    else:
        return jsonify({'ok': False, 'msg': '跨世代预测系统未加载'})


@app.route('/api/train_ml', methods=['POST'])
def api_train_ml():
    ok, msg = core.train_ml()
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/reset_account', methods=['POST'])
def api_reset_account():
    data = request.json
    account = data.get('account')
    ok, msg = core.reset_account(account)
    return jsonify({'ok': ok, 'msg': msg})


@app.route('/api/force_close', methods=['POST'])
def api_force_close():
    data = request.json
    account = data.get('account')
    ok, msg = core.force_close_account(account)
    return jsonify({'ok': ok, 'msg': msg})


@socketio.on('connect')
def on_connect():
    socketio.emit('state_update', core.get_full_state())


if __name__ == '__main__':
    print("=" * 50)
    print("  恒指期貨交易系統 v17.5 - 網頁版")
    print("  請在瀏覽器打開 http://localhost:5000")
    print("  (手機: 使用 http://<你的電腦IP>:5000)")
    print("=" * 50)
    socketio.run(app, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False, allow_unsafe_werkzeug=True)
