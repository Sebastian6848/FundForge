from datetime import datetime

from fundforge.backtesting.engine import run_strategy_backtest
from fundforge.core.errors import ServiceError
from fundforge.data.gateway import gateway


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

    nav_points = gateway.nav_history(
        fund_code, start_date, end_date, db=db, minimum=2, snapshot_id=data.get("snapshot_id")
    )["data"]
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
