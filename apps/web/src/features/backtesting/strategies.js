export const strategyCards = [
  { key: 'target_profit_plan', name: '定盈计划回测', icon: '盈', desc: '跌时吸筹、涨到目标落袋，支持手工、小鱼和大鱼计划。' },
  { key: 'fixed_amount', name: '定额计划回测', icon: '￥', desc: '按固定金额和周期持续买入。' },
  { key: 'double_down', name: '翻倍定投回测', icon: '◎', desc: '按年度资金计划低位定投，达成目标后可等待回落再止盈。' },
  { key: 'grid', name: '网格计划回测', icon: '#', desc: '跌破网格买入，反弹达到阈值卖出。' },
  { key: 'ma_timing', name: '均线定投回测', icon: 'MA', desc: '根据 MA10/MA20/MA60 判断加仓和减仓。' },
  { key: 'trend_timing', name: '趋势定投回测', icon: '↗', desc: '根据近 N 日趋势强弱调整买卖。' },
  { key: 'rocket_plan', name: '火箭计划回测', icon: '↑', desc: '回撤越深，买入金额按档位加速。' },
  { key: 'trend_drawdown', name: '趋势回撤策略', icon: '↘', desc: '结合趋势、均线和回撤做确定性风控。' },
  { key: 'two_eight_rotation', name: '二八轮动回测', icon: '2/8', desc: '强趋势提高仓位，弱趋势切换防守。' },
  { key: 'dynamic_balance', name: '动态平衡回测', icon: '≈', desc: '按目标仓位自动买入或卖出再平衡。' },
  { key: 'buy_hold', name: '收益对比', icon: 'PK', desc: '买入持有基准，用于和主动策略做对比。' },
  { key: 'kpi_analysis', name: 'KPI分析', icon: 'KPI', desc: '按回测指标生成收益、回撤、利用率评估。' },
  { key: 'download', name: '下载', icon: '▦', desc: '导出当前回测的交易记录 CSV。' }
]

export function defaultForm(threeYearsAgo, today) {
  return {
    capital: 10000,
    startDate: threeYearsAgo,
    endDate: today,
    feeRate: 0.15,
    frequency: 'monthly',
    monthDay: 1,
    weekday: 0,
    amount: 1000,
    initialAmount: 0,
    baseAmount: 1000,
    dropTriggerPercent: 3,
    multiplier: 2,
    maxMultiplier: 4,
    doubleAnnualCapital: 12000,
    doubleMinIntervalDays: 12,
    doubleFutureYears: 2,
    doubleTargetType: 'double',
    doubleTargetPercent: 20,
    doubleSellDrawdownPercent: 0,
    doubleDynamicDrawdown: false,
    gridStepPercent: 3,
    sellProfitPercent: 5,
    maxConsecutiveSell: 2,
    maDays: 20,
    belowMaFactor: 1.5,
    aboveMaSellPercent: 20,
    lookbackDays: 20,
    trendThresholdPercent: 2,
    downtrendThresholdPercent: 2,
    downtrendSellPercent: 15,
    boostFactor: 1,
    dipTriggerPercent: 4,
    dipFactor: 1.6,
    riskOffSellPercent: 12,
    targetFundPercent: 60,
    rebalanceThresholdPercent: 5,
    balanceFrequency: 'monthly',
    strongTargetPercent: 80,
    weakTargetPercent: 20,
    switchThresholdPercent: 1.5,
    buyHoldAmount: 10000,
    targetPlanType: 'manual',
    profitTargetPercent: 10,
    buyDropPercent: 3,
    targetBuyAmount: 1000,
    buyIncreasePercent: 10,
    lastBuyRiseSellPercent: 6,
    targetMaxConsecutiveSell: 2,
    startRule: 'immediate',
    startPrice: 1,
    minTradeIntervalDays: 5
  }
}

const builders = {
  target_profit_plan: f => ({
    plan_type: f.targetPlanType,
    profit_target_percent: f.profitTargetPercent,
    buy_drop_percent: f.buyDropPercent,
    buy_amount: f.targetBuyAmount,
    buy_increase_percent: f.buyIncreasePercent,
    last_buy_rise_sell_percent: f.lastBuyRiseSellPercent,
    max_consecutive_sell: f.targetMaxConsecutiveSell,
    start_rule: f.startRule,
    start_price: f.startPrice,
    min_trade_interval_days: f.minTradeIntervalDays
  }),
  fixed_amount: f => ({
    frequency: f.frequency,
    investment_type: f.frequency,
    investment_day: f.frequency === 'weekly' ? f.weekday : f.monthDay,
    weekday: f.weekday,
    month_day: f.monthDay,
    amount: f.amount,
    initial_amount: f.initialAmount
  }),
  double_down: f => ({
    annual_plan_capital: f.doubleAnnualCapital,
    min_trade_interval_days: Math.max(Number(f.doubleMinIntervalDays) || 12, 6),
    future_years: Math.max(Number(f.doubleFutureYears) || 0, 0),
    target_type: f.doubleTargetType,
    target_percent: f.doubleTargetPercent,
    sell_drawdown_percent: f.doubleSellDrawdownPercent,
    dynamic_drawdown: f.doubleDynamicDrawdown,
    multiplier: 2,
    max_multiplier: 2,
    drop_step_percent: 5,
    opportunity_drawdown_percent: 12,
    initial_low_band_percent: 8,
    lot_take_profit_percent: 10,
    restart_after_sell_drop_percent: 3
  }),
  grid: f => ({
    base_amount: f.baseAmount,
    grid_step_percent: f.gridStepPercent,
    sell_profit_percent: f.sellProfitPercent,
    max_consecutive_sell: f.maxConsecutiveSell,
    start_condition: 'immediate'
  }),
  ma_timing: f => ({
    frequency: 'weekly',
    ma_days: f.maDays,
    base_amount: f.baseAmount,
    below_ma_factor: f.belowMaFactor,
    above_ma_sell_percent: f.aboveMaSellPercent
  }),
  trend_timing: f => ({
    frequency: 'weekly',
    base_amount: f.baseAmount,
    lookback_days: f.lookbackDays,
    trend_threshold_percent: f.trendThresholdPercent,
    downtrend_threshold_percent: f.downtrendThresholdPercent,
    downtrend_sell_percent: f.downtrendSellPercent
  }),
  rocket_plan: f => ({
    frequency: 'weekly',
    base_amount: f.baseAmount,
    drop_trigger_percent: f.dropTriggerPercent,
    boost_factor: f.boostFactor,
    max_multiplier: f.maxMultiplier
  }),
  trend_drawdown: f => ({
    frequency: 'weekly',
    base_amount: f.baseAmount,
    lookback_days: f.lookbackDays,
    dip_trigger_percent: f.dipTriggerPercent,
    dip_factor: f.dipFactor,
    risk_off_sell_percent: f.riskOffSellPercent
  }),
  dynamic_balance: f => ({
    frequency: f.balanceFrequency,
    target_fund_percent: f.targetFundPercent,
    rebalance_threshold_percent: f.rebalanceThresholdPercent
  }),
  two_eight_rotation: f => ({
    frequency: 'weekly',
    lookback_days: f.lookbackDays,
    strong_target_percent: f.strongTargetPercent,
    weak_target_percent: f.weakTargetPercent,
    switch_threshold_percent: f.switchThresholdPercent
  }),
  buy_hold: f => ({
    amount: f.buyHoldAmount || f.capital
  }),
  kpi_analysis: f => ({
    frequency: f.frequency,
    amount: f.amount,
    month_day: f.monthDay,
    weekday: f.weekday
  }),
}

export function buildParams(strategy, form) {
  if (!Object.hasOwn(builders, strategy)) throw new Error('未知回测策略')
  return builders[strategy](form)
}
