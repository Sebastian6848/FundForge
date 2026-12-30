from datetime import date, timedelta
from math import sqrt

import pytest

from fundforge import FundForge
from fundforge.analytics.comparison import interval_risk
from fundforge.backtesting.engine import run_strategy_backtest
from fundforge.data.funds.fund_research import _add_history
from fundforge.data.providers.eastmoney.fund.cleaner import FundDataCleaner


def series(values):
    return [{"date": str(date(2024, 1, 1) + timedelta(days=i)), "nav": v} for i, v in enumerate(values)]


def test_excess_returns_and_geometric_growth_are_distinct():
    rows = series([100, 110, 99])
    result = FundForge.analyze_performance(rows, periods_per_year=2, window=2)
    assert result["annual_return"] == pytest.approx(-1)
    assert result["volatility"] == pytest.approx(10 * sqrt(2))
    assert result["sharpe_ratio"] == pytest.approx(-0.02 / (0.1 * sqrt(2)))
    assert result["legacy_sharpe_ratio"] == pytest.approx(-0.03 / (0.1 * sqrt(2)))
    assert result["downside_deviation"] == pytest.approx(10)
    assert result["omega_ratio"] == pytest.approx(1)
    assert result["profit_factor"] == pytest.approx(1)
    assert result["rolling_returns"][0]["return"] == pytest.approx(-1)
    assert result["win_rate"] == 50


def test_fund_summary_matches_peers_at_minimum_return_count():
    values = [1, 1.01] * 100 + [1]
    rows = series(values)
    assert FundForge.risk_metrics(rows[:-1])["annual_return_1y"] is None
    stats = FundForge.risk_metrics(rows)
    assert stats["annual_return_1y"] == 0
    assert stats["sharpe_ratio_1y"] == interval_risk(values)["sharpe"]
    assert stats["sharpe_ratio_1y"] != stats["legacy_sharpe_ratio_1y"]
    assert stats["volatility_1y"] == interval_risk(values)["volatility"]


def test_provider_and_analysis_keep_initial_crash():
    rows = FundDataCleaner().clean_array_data(
        [{"x": 1704067200000 + i * 86400000, "y": v} for i, v in enumerate([1] + [0.2] * 29)], "net_worth"
    )
    stats = FundForge.risk_metrics(rows)
    assert stats["max_drawdown_all"] == 80
    assert stats["methodology"]["extreme_dates"] == [rows[1]["date"]]
    assert FundForge.analyze_drawdowns(rows)["max_drawdown"] == -80


def test_dividend_on_ex_date_without_changing_raw_prices():
    rows = series([1] + [0.9] * 29)
    detail = {
        "basic_info": {},
        "net_worth_trend": rows,
        "accumulated_net_worth": [1],
        "dividends": [{"ex_date": rows[1]["date"], "cash_per_10": 1}],
    }
    _add_history("000001", detail, None, True, {})
    assert detail["net_worth_trend"][1]["net_worth"] == 0.9
    assert detail["risk_metrics"]["max_drawdown_all"] == 0
    assert FundForge.analyze_performance(detail["net_worth_trend"], basis="reinvest")[
        "cumulative_return"
    ] == pytest.approx(0)
    assert FundForge.analyze_performance(rows)["cumulative_return"] == pytest.approx(-10)


def test_drawdown_episodes_respect_cutoff():
    rows = series([10, 8, 9, 10, 12, 6, 13])
    stats = FundForge.analyze_drawdowns(rows, as_of=date(2024, 1, 6))
    assert stats["longest_underwater_days"] == 3
    assert stats["average_recovery_days"] == 2
    assert stats["current_drawdown"] == -50
    assert stats["worst_episodes"][0]["recovery_date"] is None
    assert stats["worst_episodes"][1]["peak_date"] == "2024-01-01"
    assert stats["worst_episodes"][1]["valley_date"] == "2024-01-02"


def test_historical_tail_uses_exact_count_even_with_ties():
    stats = FundForge.analyze_tail_risk(series([100, 80, 72, 64.8, 81]), confidence=0.5)
    assert stats["methodology"]["tail_count"] == 2
    assert stats["var"] == pytest.approx(10)
    assert stats["cvar"] == pytest.approx(15)
    assert stats["worst_period"]["return"] == pytest.approx(-20)
    assert stats["worst_month"]["return"] == pytest.approx(-19)
    assert stats["loss_probability"] == 75
    with pytest.raises(ValueError):
        FundForge.analyze_tail_risk(series([1, 2]), confidence=1)


def test_benchmark_aligns_levels_before_returns():
    a = series([100, 200, 110, 99])
    b = series([100, 1, 110, 99])
    del b[1]
    stats = FundForge.analyze_benchmark(a, b, window=2)
    assert stats["beta"] == pytest.approx(1)
    assert stats["alpha"] == pytest.approx(0)
    assert stats["tracking_error"] == 0
    assert stats["information_ratio"] is None
    assert stats["rolling"][0]["date"] == a[-1]["date"]


def test_contributions_sum_and_flat_asset_has_no_correlation():
    histories = {"a": series([1, 1.1, 1, 1.2]), "b": series([1, 1, 1.1, 1.05]), "cash": series([1] * 4)}
    stats = FundForge.analyze_diversification(histories, {"a": 0.5, "b": 0.3, "cash": 0.2}, window=2)
    assert stats["correlation"]["cash"]["a"] is None
    assert stats["hhi"] == pytest.approx(0.38)
    assert len(stats["rolling"][0]["values"]) == 2
    parts = stats["risk_contribution"].values()
    assert sum(item["share"] for item in parts) == pytest.approx(100)
    assert sum(item["component"] for item in parts) == pytest.approx(stats["volatility"])
    with pytest.raises(ValueError):
        FundForge.analyze_diversification(histories, {"a": 1, "b": 0.1, "cash": -0.1})


def test_plan_capital_and_initial_fee_are_included():
    result = run_strategy_backtest(
        series([1, 1]), "fixed_amount", 1000, fee_rate=0.01, params={"amount": 100, "frequency": "monthly"}
    )
    stats = result["summary"]
    assert stats["peak_deployed"] == 100
    assert stats["return_rate"] == -1
    assert stats["plan_return_rate"] == stats["max_drawdown"] == -0.1
    assert stats["annual_return"] is stats["plan_annual_return"] is None


def test_stress_requires_full_coverage_and_exact_boundaries():
    amounts = {"a": 100, "cash": 200}
    custom = FundForge.stress_test_portfolio(amounts, shocks={"a": -0.3, "cash": 0})
    assert custom["return_pct"] == pytest.approx(-10)
    histories = {"a": series([100, 70]), "cash": series([1, 1])}
    historical = FundForge.stress_test_portfolio(
        amounts, histories=histories, start=date(2024, 1, 1), end=date(2024, 1, 2)
    )
    assert historical["pnl"] == pytest.approx(custom["pnl"])
    with pytest.raises(ValueError):
        FundForge.stress_test_portfolio(amounts, shocks={"a": -0.3})
    with pytest.raises(ValueError):
        FundForge.stress_test_portfolio(
            amounts, histories=histories, start=date(2023, 12, 31), end=date(2024, 1, 2)
        )


def test_fund_disclosure_is_partial_and_dated():
    dates = ["2023-12-31", "2024-03-31"]
    detail = {
        "portfolio": {"report_date": dates[1], "stock_codes": [{"code": "A", "ratio": 7}]},
        "scale_fluctuation": {"categories": dates, "series": [{"y": 10}, {"y": 8}]},
        "holder_structure": {"categories": dates, "series": [{"name": "机构持有比例", "data": [12, 15]}]},
    }
    report = FundForge.analyze_fund_risk(detail, date(2024, 4, 20))
    assert report["size_change_pct"] == pytest.approx(-20)
    assert report["size_percentile"] == 50
    assert report["report_age_days"] == 20
    assert report["top_10_disclosed_pct"] == 7
    assert report["institution_pct"] == 15
    assert FundForge.analyze_fund_risk({}, date(2024, 4, 20))["top_10_disclosed_pct"] is None


def test_sell_releases_only_the_cost_of_shares_sold():
    from fundforge.backtesting.accounting import _new_state
    from fundforge.backtesting.execution import _buy, _sell

    state = _new_state(1000)
    trades, signals = [], []
    _buy("2024-01-01", 2, 500, state, trades, signals, 0, "buy")
    _sell("2024-01-02", 3, 100, state, trades, signals, 0, "partial")
    assert state["invested"] == 300
    assert state["cash"] == 800
    _sell("2024-01-03", 4, 150, state, trades, signals, 0, "close")
    assert state["invested"] == state["shares"] == 0
    assert state["cash"] == 1400
