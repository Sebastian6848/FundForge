from datetime import datetime

from fundforge.backtesting.engine import run_strategy_backtest
from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_loads
from fundforge.data.providers.data_bridge.client import get_data_service_client
from fundforge.data.snapshots import read_snapshot
from fundforge.infrastructure.database.models import FundTrend


def _extract_nav_points_from_payload(payload):
    if not isinstance(payload, dict):
        return []
    data = payload.get('data', payload)
    if isinstance(data, dict):
        if isinstance(data.get('items'), list):
            return data.get('items')
        if isinstance(data.get('navHistory'), dict):
            nav_data = data['navHistory'].get('data')
            if isinstance(nav_data, dict) and isinstance(nav_data.get('items'), list):
                return nav_data.get('items')
            if isinstance(nav_data, list):
                return nav_data
    return []


def _load_backtest_nav_points(db, fund_code, start_date, end_date):
    trend = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
    nav_points = []
    if trend:
        raw_points = _json_loads(trend.net_worth_trend_json, [])
        for item in raw_points:
            date_str = str(item.get('date') or '').split(' ')[0]
            nav = item.get('net_worth')
            if date_str and start_date <= date_str <= end_date:
                nav_points.append({'date': date_str, 'net_worth': nav})

    if len(nav_points) >= 2:
        return nav_points

    try:
        payload = get_data_service_client().get_fund_nav_history(
            fund_code,
            start_date=start_date.replace('-', ''),
            end_date=end_date.replace('-', ''),
        )
        items = _extract_nav_points_from_payload(payload)
        nav_points = []
        for item in items:
            date_str = str(item.get('date') or item.get('navDate') or '').split(' ')[0]
            if len(date_str) == 8 and date_str.isdigit():
                date_str = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
            nav = item.get('nav')
            if nav is None:
                nav = item.get('net_worth')
            if date_str and start_date <= date_str <= end_date:
                nav_points.append({'date': date_str, 'nav': nav})
        return nav_points
    except Exception as exc:
        print(f"backtest nav fallback unavailable for {fund_code}: {exc}", flush=True)
        return nav_points


def _safe_float_param(data, key, default):
    value = data.get(key)
    if value is None or value == '':
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def run_backtest(db, data):
    fund_code = str(data.get('fund_code') or '').strip()
    start_date = str(data.get('start_date') or '').strip()
    end_date = str(data.get('end_date') or '').strip()
    strategy_type = data.get('strategy_type') or 'fixed_amount'
    params = data.get('params') if isinstance(data.get('params'), dict) else {}

    if not all([fund_code, start_date, end_date]):
        raise ServiceError({'error': 'Missing required parameters'}, 400)

    try:
        datetime.strptime(start_date, '%Y-%m-%d')
        datetime.strptime(end_date, '%Y-%m-%d')
    except ValueError:
        raise ServiceError({'error': 'Invalid date format, expected YYYY-MM-DD'}, 400)

    capital = _safe_float_param(data, 'capital', 10000)
    fee_rate = _safe_float_param(data, 'fee_rate', 0.15) / 100
    if capital <= 0:
        raise ServiceError({'error': 'capital must be greater than 0'}, 400)

    if data.get('snapshot_id'):
        detail = read_snapshot(db, fund_code, data['snapshot_id'])
        nav_points = [
            item
            for item in detail.get('net_worth_trend') or []
            if start_date <= str(item.get('date', ''))[:10] <= end_date
        ]
    else:
        nav_points = _load_backtest_nav_points(db, fund_code, start_date, end_date)
    if len(nav_points) < 2:
        raise ServiceError(
            {
                'error': f'Insufficient data in range {start_date} to {end_date}. Found {len(nav_points)} records.'
            },
            400,
        )

    result = run_strategy_backtest(
        nav_points=nav_points,
        strategy_type=strategy_type,
        capital=capital,
        fee_rate=fee_rate,
        params=params,
    )
    if 'error' in result:
        raise ServiceError(result, 400)
    return result


def fixed_investment(db, data):
    investment_type = data.get('investment_type', 'monthly')
    payload = {
        'fund_code': data.get('fund_code'),
        'start_date': data.get('start_date'),
        'end_date': data.get('end_date'),
        'strategy_type': 'fixed_amount',
        'capital': _safe_float_param(data, 'capital', _safe_float_param(data, 'total_capital', 10000)),
        'fee_rate': _safe_float_param(data, 'fee_rate', 0.15),
        'params': {
            'frequency': investment_type,
            'investment_type': investment_type,
            'investment_day': data.get('investment_day'),
            'amount': _safe_float_param(data, 'amount', 1000),
            'initial_amount': _safe_float_param(data, 'initial_amount', 0),
        },
    }
    return run_backtest(db, payload)
