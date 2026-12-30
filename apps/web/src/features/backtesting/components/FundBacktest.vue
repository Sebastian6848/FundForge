<template>
  <div class="fund-backtest">
    <header class="page-title">
      <div>
        <h2>投资回测</h2>
        <p>多策略基金历史回测，按单位净值模拟，未计分红。投入收益按初始现金减最低现金余额计算，计划收益按初始总资金计算。未满 30 天不显示年化。</p>
      </div>
      <div class="flow-steps">
        <span class="active">1 选择策略</span>
        <span :class="{ active: currentFundCode }">2 选择基金</span>
        <span :class="{ active: result }">3 查看结果</span>
      </div>
    </header>

    <section class="strategy-section">
      <div class="section-head">
        <div>
          <h3>选择回测方式</h3>
          <p>{{ activeStrategy?.desc }}</p>
        </div>
        <span class="strategy-count">{{ strategyCards.length }} 项策略/工具</span>
      </div>
      <div class="strategy-board">
        <button
          v-for="item in strategyCards"
          :key="item.key"
          class="strategy-card"
          :class="{ active: selectedStrategy === item.key, disabled: item.disabled }"
          :disabled="item.disabled"
          @click="handleStrategyCard(item)"
          :title="item.desc"
        >
          <span class="strategy-icon">{{ item.icon }}</span>
          <span class="strategy-name">{{ item.name }}</span>
          <span class="strategy-desc">{{ item.desc }}</span>
        </button>
      </div>
    </section>

    <section v-if="error" class="error-message">{{ error }}</section>

    <section class="fund-picker" v-if="!currentFundCode">
      <div class="picker-copy">
        <span class="step-kicker">下一步</span>
        <h3>为「{{ activeStrategy?.name }}」选择回测基金</h3>
        <p>先确定策略，再选择基金。选中基金后即可调整参数并开始回测。</p>
      </div>
      <FundSearch @fund-selected="handleFundSelected" />
    </section>

    <template v-else>
      <section class="selected-fund">
        <div>
          <span>当前基金</span>
          <strong>{{ currentFundCode }}</strong>
          <em v-if="currentFundName">{{ currentFundName }}</em>
        </div>
        <button class="ghost-btn" @click="changeFund">更换基金</button>
      </section>

      <div class="workbench">
        <main class="result-pane">
          <section class="chart-panel">
            <div class="panel-head">
              <div>
                <h3>回测交易图 - {{ currentFundName || currentFundCode }}</h3>
                <p>{{ activeStrategy?.desc }}</p>
              </div>
              <div class="chart-tabs">
                <button :class="{ active: chartType === 'asset' }" @click="chartType = 'asset'">资产</button>
                <button :class="{ active: chartType === 'return' }" @click="chartType = 'return'">收益率</button>
              </div>
            </div>
            <div ref="chartEl" class="chart-container"></div>
            <div v-if="!result && !loading" class="empty-chart">设置参数后点击开始回测</div>
          </section>

          <section class="stats-panel" v-if="result">
            <h3>核心指标统计</h3>
            <table class="stats-table">
              <tbody>
                <tr v-for="row in metricRows" :key="row.label">
                  <td>{{ row.label }}</td>
                  <td :class="row.className">{{ row.value }}</td>
                </tr>
              </tbody>
            </table>
          </section>

          <section class="trades-panel" v-if="result">
            <div class="panel-head compact">
              <h3>买卖记录</h3>
              <button class="ghost-btn" @click="exportTrades">导出CSV</button>
            </div>
            <div class="table-scroll">
              <table class="trade-table">
                <thead>
                  <tr>
                    <th>序号</th>
                    <th>日期</th>
                    <th>类型</th>
                    <th>交易金额</th>
                    <th>持有份额</th>
                    <th>成本(元)</th>
                    <th>单位净值</th>
                    <th>累计净值</th>
                    <th>累计收益(元)</th>
                    <th>累计收益率</th>
                    <th>阶段状态</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="trade in paginatedTrades" :key="trade.index" :class="trade.type">
                    <td>{{ trade.index }}</td>
                    <td>{{ trade.date }}</td>
                    <td>{{ trade.type_label }}</td>
                    <td>{{ formatMoney(trade.amount) }}</td>
                    <td>{{ formatTradeShares(trade.holding_shares) }}</td>
                    <td>{{ formatMoney(trade.cost) }}</td>
                    <td>{{ formatNumber(trade.nav, 4) }}</td>
                    <td>{{ formatNumber(trade.acc_nav, 4) }}</td>
                    <td :class="returnClass(trade.return)">{{ formatMoney(trade.return) }}</td>
                    <td :class="returnClass(trade.return_rate)">{{ formatPercent(trade.return_rate) }}</td>
                    <td>{{ trade.status }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="pagination" v-if="totalPages > 1">
              <button @click="currentPage--" :disabled="currentPage === 1">上一页</button>
              <span>{{ currentPage }} / {{ totalPages }}</span>
              <button @click="currentPage++" :disabled="currentPage === totalPages">下一页</button>
            </div>
          </section>
        </main>

        <aside class="params-panel">
          <div class="side-title">
            <strong>{{ activeStrategy?.name }}</strong>
            <template v-if="selectedStrategy === 'target_profit_plan'">
              <div class="strategy-note title-note">
                <span>按参考工具口径计算份额和收益，申购/赎回费率不参与定盈买卖记录。阶段达标后，下一交易日自动开启新阶段。</span>
              </div>
            </template>
            <span v-else>{{ activeStrategy?.desc }}</span>
          </div>

          <label class="field" v-if="selectedStrategy !== 'double_down'">
            <span>总计划资金</span>
            <div class="input-unit">
              <input type="number" v-model.number="form.capital" min="1" step="1000" />
              <b>元</b>
            </div>
          </label>

          <div class="field-row" v-if="selectedStrategy !== 'double_down'">
            <label class="field">
              <span>起始日期</span>
              <input type="date" v-model="form.startDate" :max="form.endDate" />
            </label>
            <label class="field">
              <span>结束日期</span>
              <input type="date" v-model="form.endDate" :min="form.startDate" :max="today" />
            </label>
          </div>

          <label class="field" v-if="selectedStrategy !== 'target_profit_plan' && selectedStrategy !== 'double_down'">
            <span>申购/赎回费率</span>
            <div class="input-unit">
              <input type="number" v-model.number="form.feeRate" min="0" max="2" step="0.01" />
              <b>%</b>
            </div>
          </label>

          <template v-if="selectedStrategy === 'target_profit_plan'">
            <div class="target-mode">
              <label :class="['mode-option', { active: form.targetPlanType === 'manual' }]">
                <input type="radio" value="manual" v-model="form.targetPlanType" @change="applyTargetPlanPreset" />
                <span>手工配参数</span>
              </label>
              <label :class="['mode-option', { active: form.targetPlanType === 'auto_small' }]">
                <input type="radio" value="auto_small" v-model="form.targetPlanType" @change="applyTargetPlanPreset" />
                <span>自动抓小鱼</span>
              </label>
              <label :class="['mode-option', { active: form.targetPlanType === 'auto_big' }]">
                <input type="radio" value="auto_big" v-model="form.targetPlanType" @change="applyTargetPlanPreset" />
                <span>自动捞大鱼</span>
              </label>
            </div>

            <label class="field target-field">
              <span>首次买入</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.targetBuyAmount" min="0" step="100" :disabled="targetPlanAuto" />
                <b>元</b>
              </div>
            </label>

            <label class="field target-field">
              <span>盈利达到</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.profitTargetPercent" min="0" step="0.1" :disabled="targetPlanAuto" />
                <b>%</b>
              </div>
              <em>则卖出全部持仓，并在下一交易日开启新阶段。</em>
            </label>

            <label class="field target-field">
              <span>比上一次交易跌幅超过</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.buyDropPercent" min="0" step="0.1" :disabled="targetPlanAuto" />
                <b>%</b>
              </div>
              <em>则继续买入一笔。</em>
            </label>

            <label class="field target-field">
              <span>连续买入时，每次增加</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.buyIncreasePercent" min="0" step="0.1" :disabled="targetPlanAuto" />
                <b>%</b>
              </div>
              <em>为 0 时，每次都按首次买入金额执行。</em>
            </label>

            <label class="field target-field">
              <span>最后一笔买入，涨幅达到</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.lastBuyRiseSellPercent" min="0" step="0.1" :disabled="targetPlanAuto" />
                <b>%</b>
              </div>
              <em>若当前阶段有多笔持仓，则卖出最后一笔回笼资金。</em>
            </label>

            <label class="field target-field">
              <span>最多连续卖出</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.targetMaxConsecutiveSell" min="1" step="1" :disabled="targetPlanAuto" />
                <b>笔</b>
              </div>
            </label>

            <div class="start-rule">
              <strong>首次启动规则</strong>
              <label>
                <input type="radio" value="immediate" v-model="form.startRule" />
                <span>首次无条件启动</span>
              </label>
              <label>
                <input type="radio" value="ma10_above_ma60" v-model="form.startRule" />
                <span>MA10 在 MA60 之上则启动</span>
              </label>
              <label>
                <input type="radio" value="price_gt" v-model="form.startRule" />
                <span>价格大于指定净值则启动</span>
              </label>
              <label>
                <input type="radio" value="price_lt" v-model="form.startRule" />
                <span>价格小于指定净值则启动</span>
              </label>
            </div>

            <label class="field target-field" v-if="form.startRule === 'price_gt' || form.startRule === 'price_lt'">
              <span>启动净值</span>
              <input type="number" v-model.number="form.startPrice" min="0" step="0.0001" />
            </label>
          </template>

          <template v-else-if="selectedStrategy === 'fixed_amount'">
            <label class="field">
              <span>投资频率</span>
              <select v-model="form.frequency">
                <option value="monthly">每月定投</option>
                <option value="weekly">每周定投</option>
                <option value="daily">每日定投</option>
                <option value="lump_sum">一次性买入</option>
              </select>
            </label>
            <label class="field" v-if="form.frequency === 'monthly'">
              <span>每月买入日</span>
              <input type="number" v-model.number="form.monthDay" min="1" max="28" />
            </label>
            <label class="field" v-if="form.frequency === 'weekly'">
              <span>每周买入日</span>
              <select v-model.number="form.weekday">
                <option :value="0">周一</option>
                <option :value="1">周二</option>
                <option :value="2">周三</option>
                <option :value="3">周四</option>
                <option :value="4">周五</option>
              </select>
            </label>
            <money-field label="每期金额" v-model="form.amount" />
            <money-field label="首次额外买入" v-model="form.initialAmount" />
          </template>

          <template v-else-if="selectedStrategy === 'double_down'">
            <money-field label="每年计划资金" v-model="form.doubleAnnualCapital" />
            <label class="field">
              <span>定投最小间隔</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.doubleMinIntervalDays" min="6" step="1" />
                <b>天</b>
              </div>
            </label>
            <label class="field">
              <span>最多可以使用未来</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.doubleFutureYears" min="0" step="1" />
                <b>年</b>
              </div>
            </label>

            <div class="start-rule double-targets">
              <strong>投资目标</strong>
              <label>
                <input type="radio" value="double" v-model="form.doubleTargetType" />
                <span>达到翻倍</span>
              </label>
              <label>
                <input type="radio" value="annual_return" v-model="form.doubleTargetType" />
                <span>年化收益大于</span>
              </label>
              <percent-field v-if="form.doubleTargetType === 'annual_return'" label="" v-model="form.doubleTargetPercent" />
              <label>
                <input type="radio" value="absolute_return" v-model="form.doubleTargetType" />
                <span>绝对涨幅大于</span>
              </label>
              <percent-field v-if="form.doubleTargetType === 'absolute_return'" label="" v-model="form.doubleTargetPercent" />
            </div>

            <label class="field">
              <span>达到目标后，且回落</span>
              <div class="input-unit">
                <input type="number" v-model.number="form.doubleSellDrawdownPercent" min="0" step="0.1" />
                <b>%</b>
              </div>
            </label>

            <label class="check-field">
              <input type="checkbox" v-model="form.doubleDynamicDrawdown" />
              <span>动态增加回落值</span>
            </label>

            <div class="field-row">
              <label class="field">
                <span>起始日期</span>
                <input type="date" v-model="form.startDate" :max="form.endDate" />
              </label>
              <label class="field">
                <span>结束日期</span>
                <input type="date" v-model="form.endDate" :min="form.startDate" :max="today" />
              </label>
            </div>
          </template>

          <template v-else-if="selectedStrategy === 'grid'">
            <money-field label="每格金额" v-model="form.baseAmount" />
            <percent-field label="网格间距" v-model="form.gridStepPercent" />
            <percent-field label="止盈卖出阈值" v-model="form.sellProfitPercent" />
            <label class="field">
              <span>最多连续卖出</span>
              <input type="number" v-model.number="form.maxConsecutiveSell" min="1" step="1" />
            </label>
          </template>

          <template v-else-if="selectedStrategy === 'ma_timing'">
            <label class="field">
              <span>均线周期</span>
              <select v-model.number="form.maDays">
                <option :value="10">MA10</option>
                <option :value="20">MA20</option>
                <option :value="60">MA60</option>
              </select>
            </label>
            <money-field label="基础买入金额" v-model="form.baseAmount" />
            <label class="field">
              <span>低于均线加仓倍数</span>
              <input type="number" v-model.number="form.belowMaFactor" min="0" step="0.1" />
            </label>
            <percent-field label="高于均线减仓比例" v-model="form.aboveMaSellPercent" />
          </template>

          <template v-else-if="selectedStrategy === 'trend_timing'">
            <money-field label="基础买入金额" v-model="form.baseAmount" />
            <label class="field">
              <span>趋势观察天数</span>
              <input type="number" v-model.number="form.lookbackDays" min="3" step="1" />
            </label>
            <percent-field label="向上趋势阈值" v-model="form.trendThresholdPercent" />
            <percent-field label="转弱减仓阈值" v-model="form.downtrendThresholdPercent" />
            <percent-field label="转弱减仓比例" v-model="form.downtrendSellPercent" />
          </template>

          <template v-else-if="selectedStrategy === 'rocket_plan'">
            <money-field label="基础买入金额" v-model="form.baseAmount" />
            <percent-field label="回撤触发阈值" v-model="form.dropTriggerPercent" />
            <label class="field">
              <span>每档加速倍数</span>
              <input type="number" v-model.number="form.boostFactor" min="0" step="0.5" />
            </label>
            <label class="field">
              <span>最高加速倍数</span>
              <input type="number" v-model.number="form.maxMultiplier" min="1" step="1" />
            </label>
          </template>

          <template v-else-if="selectedStrategy === 'trend_drawdown'">
            <money-field label="基础买入金额" v-model="form.baseAmount" />
            <label class="field">
              <span>趋势观察天数</span>
              <input type="number" v-model.number="form.lookbackDays" min="3" step="1" />
            </label>
            <percent-field label="低位加仓阈值" v-model="form.dipTriggerPercent" />
            <label class="field">
              <span>低位加仓倍数</span>
              <input type="number" v-model.number="form.dipFactor" min="1" step="0.1" />
            </label>
            <percent-field label="风控减仓比例" v-model="form.riskOffSellPercent" />
          </template>

          <template v-else-if="selectedStrategy === 'dynamic_balance'">
            <percent-field label="目标基金仓位" v-model="form.targetFundPercent" />
            <percent-field label="再平衡偏离阈值" v-model="form.rebalanceThresholdPercent" />
            <label class="field">
              <span>检查频率</span>
              <select v-model="form.balanceFrequency">
                <option value="monthly">每月</option>
                <option value="weekly">每周</option>
                <option value="daily">每日</option>
              </select>
            </label>
          </template>

          <template v-else-if="selectedStrategy === 'two_eight_rotation'">
            <label class="field">
              <span>轮动观察天数</span>
              <input type="number" v-model.number="form.lookbackDays" min="3" step="1" />
            </label>
            <percent-field label="进攻仓位" v-model="form.strongTargetPercent" />
            <percent-field label="防守仓位" v-model="form.weakTargetPercent" />
            <percent-field label="切换动量阈值" v-model="form.switchThresholdPercent" />
          </template>

          <template v-else-if="selectedStrategy === 'buy_hold'">
            <money-field label="买入持有金额" v-model="form.buyHoldAmount" />
          </template>

          <template v-else-if="selectedStrategy === 'kpi_analysis'">
            <money-field label="KPI测算金额" v-model="form.amount" />
            <label class="field">
              <span>测算频率</span>
              <select v-model="form.frequency">
                <option value="monthly">每月</option>
                <option value="weekly">每周</option>
                <option value="daily">每日</option>
              </select>
            </label>
          </template>

          <div class="action-row">
            <button class="primary-btn" @click="runBacktest" :disabled="loading">
              {{ loading ? '计算中...' : '开始回测' }}
            </button>
            <button class="ghost-btn" @click="resetParams" :disabled="loading">重置</button>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onUnmounted, nextTick, h } from 'vue'
import * as echarts from '../../../shared/charts'
import { strategyCards, defaultForm, buildParams } from '../strategies'
import { tradingDate } from '../../../shared/dates'
import { backtestAPI } from '../api'
import FundSearch from '../../funds/components/FundSearch.vue'
import { baseAxisLabel, baseLegend, baseSplitLine, baseTooltip, getChartPalette, useIsDark } from '../../../shared/chartTheme'

function numericField(unit, step) {
  return {
    props: ['modelValue', 'label', 'disabled'],
    emits: ['update:modelValue'],
    render() {
      return h('label', { class: 'field' }, [
        h('span', this.label),
        h('div', { class: 'input-unit' }, [
          h('input', {
            type: 'number', min: '0', step,
            value: this.modelValue,
            disabled: this.disabled,
            onInput: event => this.$emit('update:modelValue', event.target.value === '' ? '' : event.target.valueAsNumber)
          }),
          h('b', unit)
        ])
      ])
    }
  }
}

const MoneyField = numericField('元', '100')
const PercentField = numericField('%', '0.1')

export default {
  name: 'FundBacktest',
  components: { FundSearch, MoneyField, PercentField },
  props: {
    fundCode: {
      type: String,
      default: ''
    }
  },
  setup(props) {
    const today = tradingDate()
    const isDark = useIsDark()
    const threeYearsAgo = tradingDate(new Date(Date.now() - 3 * 365 * 24 * 60 * 60 * 1000))
    const currentFundCode = ref(props.fundCode || '')
    const currentFundName = ref('')
    const selectedStrategy = ref('target_profit_plan')
    const loading = ref(false)
    const error = ref('')
    const result = ref(null)
    const chartEl = ref(null)
    const chartType = ref('asset')
    const currentPage = ref(1)
    const pageSize = 30
    let chartInstance = null


    const activeStrategy = computed(() => strategyCards.find(item => item.key === selectedStrategy.value))
    const targetPlanAuto = computed(() => form.value.targetPlanType === 'auto_small' || form.value.targetPlanType === 'auto_big')

    const form = ref(defaultForm(threeYearsAgo, today))

    watch(() => props.fundCode, code => {
      if (code) currentFundCode.value = code
    })

    watch(() => [form.value.capital, form.value.targetPlanType], () => {
      if (targetPlanAuto.value) applyTargetPlanPreset()
    })

    watch(chartType, () => updateChart())
    watch(isDark, () => updateChart())
    watch(result, async val => {
      if (val) {
        await nextTick()
        initChart()
      }
    })

    const metricRows = computed(() => {
      if (!result.value) return []
      const s = result.value.summary
      return [
        { label: '持有天数', value: `${s.holding_days || 0} 天` },
        { label: '最大成本', value: `${formatMoney(s.max_cost)} 元` },
        { label: '累计收益', value: `${formatMoney(s.total_return)} 元`, className: returnClass(s.total_return) },
        { label: '平均投入资金', value: `${formatMoney(s.average_invested)} 元` },
        { label: '最大净投入', value: `${formatMoney(s.peak_deployed)} 元` },
        { label: '投入资金收益率', value: formatPercent(s.return_rate), className: returnClass(s.return_rate) },
        { label: '投入资金年化收益率', value: formatPercent(s.annual_return), className: returnClass(s.annual_return) },
        { label: '总计划资金', value: `${formatMoney(s.total_capital)} 元` },
        { label: '计划资金收益率', value: formatPercent(s.plan_return_rate), className: returnClass(s.plan_return_rate) },
        { label: '计划资金年化收益率', value: formatPercent(s.plan_annual_return), className: returnClass(s.plan_annual_return) },
        { label: '最大回撤', value: formatPercent(s.max_drawdown), className: 'negative' },
        { label: '资金平均利用率', value: formatPercent(s.capital_usage_rate) },
        { label: '买入次数', value: `${s.buy_count || 0} 次` },
        { label: '卖出次数', value: `${s.sell_count || 0} 次` },
        { label: '阶段完成次数', value: `${s.completed_cycles || 0} 次` }
      ]
    })

    const paginatedTrades = computed(() => {
      const trades = result.value?.trades || []
      const start = (currentPage.value - 1) * pageSize
      return trades.slice(start, start + pageSize)
    })

    const totalPages = computed(() => {
      const trades = result.value?.trades || []
      return Math.ceil(trades.length / pageSize)
    })


    function applyTargetPlanPreset() {
      if (form.value.targetPlanType === 'auto_small') {
        form.value.targetBuyAmount = Math.round(form.value.capital / 10)
        form.value.profitTargetPercent = 10
        form.value.buyDropPercent = 3
        form.value.buyIncreasePercent = 10
        form.value.lastBuyRiseSellPercent = 6
        form.value.targetMaxConsecutiveSell = 2
      } else if (form.value.targetPlanType === 'auto_big') {
        form.value.targetBuyAmount = Math.round(form.value.capital / 5)
        form.value.profitTargetPercent = 20
        form.value.buyDropPercent = 5
        form.value.buyIncreasePercent = 20
        form.value.lastBuyRiseSellPercent = 10
        form.value.targetMaxConsecutiveSell = 2
      }
    }

    function handleStrategyCard(item) {
      if (item.key === 'download') {
        exportTrades()
        return
      }
      selectStrategy(item.key)
    }

    function selectStrategy(key) {
      selectedStrategy.value = key
      result.value = null
      error.value = ''
      currentPage.value = 1
    }

    function handleFundSelected(fund) {
      currentFundCode.value = fund.CODE || fund.fund_code || fund.code || ''
      currentFundName.value = fund.NAME || fund.fund_name || fund.name || ''
      result.value = null
      error.value = ''
    }

    function changeFund() {
      currentFundCode.value = ''
      currentFundName.value = ''
      result.value = null
      error.value = ''
    }

    function resetParams() {
      form.value = defaultForm(threeYearsAgo, today)
      result.value = null
      error.value = ''
      currentPage.value = 1
    }

    function exportTrades() {
      if (!result.value || !result.value.trades?.length) {
        error.value = '请先完成一次回测，再导出交易记录'
        return
      }
      const headers = ['序号', '日期', '类型', '交易金额', '持有份额', '成本', '单位净值', '累计收益', '累计收益率', '阶段状态']
      const rows = result.value.trades.map(trade => [
        trade.index,
        trade.date,
        trade.type_label,
        trade.amount,
        trade.holding_shares,
        trade.cost,
        trade.nav,
        trade.return,
        formatPercent(trade.return_rate),
        trade.status
      ])
      const csv = [headers, ...rows]
        .map(row => row.map(cell => `"${String(cell ?? '').replace(/"/g, '""')}"`).join(','))
        .join('\n')
      const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${currentFundCode.value || 'fund'}-${selectedStrategy.value}-backtest.csv`
      link.style.display = 'none'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
      error.value = ''
    }

    let runId = 0
    watch([selectedStrategy, currentFundCode, form], () => {
      runId++
      loading.value = false
    }, { deep: true, flush: 'sync' })

    async function runBacktest() {
      const id = ++runId
      if (!currentFundCode.value) {
        error.value = '请先为当前回测方式选择基金'
        return
      }
      if (!form.value.startDate || !form.value.endDate) {
        error.value = '请选择起止日期'
        return
      }
      loading.value = true
      error.value = ''
      result.value = null
      currentPage.value = 1
      try {
        const requestCapital = selectedStrategy.value === 'double_down'
          ? getDoublePlanTotalCapital()
          : form.value.capital
        const response = await backtestAPI.runStrategy({
          fund_code: currentFundCode.value,
          strategy_type: selectedStrategy.value,
          start_date: form.value.startDate,
          end_date: form.value.endDate,
          capital: requestCapital,
          fee_rate: ['double_down', 'target_profit_plan'].includes(selectedStrategy.value) ? 0 : form.value.feeRate,
          params: buildParams(selectedStrategy.value, form.value)
        })
        if (id === runId) result.value = response.data
      } catch (err) {
        if (id !== runId) return
        error.value = err.response?.data?.error || err.response?.data?.message || '回测失败，请稍后重试'
      } finally {
        if (id === runId) loading.value = false
      }
    }

    function getDoublePlanTotalCapital() {
      const start = new Date(form.value.startDate)
      const end = new Date(form.value.endDate)
      const annual = Math.max(Number(form.value.doubleAnnualCapital) || 0, 0)
      const futureYears = Math.max(Number(form.value.doubleFutureYears) || 0, 0)
      if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime()) || annual <= 0) {
        return form.value.capital
      }
      const diffDays = Math.max((end.getTime() - start.getTime()) / (24 * 60 * 60 * 1000), 0)
      const elapsedYears = Math.max(Math.floor(diffDays / 365.25) + 1, 1)
      return annual * (elapsedYears + futureYears)
    }

    function initChart() {
      if (!chartEl.value || !result.value) return
      if (chartInstance) chartInstance.dispose()
      chartInstance = echarts.init(chartEl.value)
      updateChart()
    }

    function updateChart() {
      if (!chartInstance || !result.value) return
      const timeline = result.value.timeline || []
      const signals = result.value.signals || []
      const dates = timeline.map(item => item.date)
      const signalMap = new Map(signals.map(item => [item.date, item]))
      const buyPoints = []
      const sellPoints = []
      timeline.forEach((item, index) => {
        const signal = signalMap.get(item.date)
        if (signal?.type === 'buy') buyPoints.push({ coord: [index, item.nav], value: '买' })
        if (signal?.type === 'sell') sellPoints.push({ coord: [index, item.nav], value: '卖' })
      })

      const dark = isDark.value
      const p = getChartPalette(dark)
      const series = [
        {
          name: '单位净值',
          type: 'line',
          data: timeline.map(item => item.nav),
          yAxisIndex: 0,
          smooth: false,
          symbol: 'none',
          lineStyle: { color: p.primary, width: 2 },
          itemStyle: { color: p.primary },
          markPoint: {
            symbolSize: 28,
            data: [
              ...buyPoints.map(pt => ({ ...pt, itemStyle: { color: p.down } })),
              ...sellPoints.map(pt => ({ ...pt, itemStyle: { color: p.up } }))
            ],
            label: { color: '#fff', fontWeight: 600, fontSize: 11 }
          }
        }
      ]

      if (chartType.value === 'asset') {
        series.push(
          {
            name: '持仓成本',
            type: 'line',
            data: timeline.map(item => item.invested),
            yAxisIndex: 1,
            symbol: 'none',
            lineStyle: { color: p.muted, width: 1.5, type: 'dashed' },
            itemStyle: { color: p.muted }
          },
          {
            name: '总资产',
            type: 'line',
            data: timeline.map(item => item.total_asset),
            yAxisIndex: 1,
            symbol: 'none',
            lineStyle: { color: p.secondary, width: 2 },
            itemStyle: { color: p.secondary }
          }
        )
      } else {
        series.push({
          name: '累计收益率',
          type: 'line',
          data: timeline.map(item => item.return_rate),
          yAxisIndex: 1,
          symbol: 'none',
          lineStyle: { color: p.secondary, width: 2 },
          itemStyle: { color: p.secondary }
        })
      }

      chartInstance.setOption({
        backgroundColor: 'transparent',
        tooltip: baseTooltip(dark),
        legend: baseLegend(dark, { top: 4, bottom: undefined }),
        grid: { left: 48, right: 58, top: 44, bottom: 42 },
        xAxis: {
          type: 'category',
          data: dates,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark, { formatter: v => v.slice(5) })
        },
        yAxis: [
          { type: 'value', name: '净值', scale: true, nameTextStyle: { color: p.textMuted, fontSize: 11 }, axisLabel: baseAxisLabel(dark), splitLine: baseSplitLine(dark) },
          {
            type: 'value',
            name: chartType.value === 'asset' ? '金额' : '收益率',
            nameTextStyle: { color: p.textMuted, fontSize: 11 },
            splitLine: { show: false },
            axisLabel: baseAxisLabel(dark, { formatter: chartType.value === 'asset' ? v => `${Math.round(v / 1000)}k` : '{value}%' })
          }
        ],
        dataZoom: [{ type: 'inside' }, { height: 16, bottom: 8 }],
        series
      }, true)
    }

    function formatMoney(value) {
      const num = Number(value)
      return Number.isFinite(num) ? num.toFixed(2) : '0.00'
    }

    function formatNumber(value, digits = 2) {
      const num = Number(value)
      return Number.isFinite(num) ? num.toFixed(digits) : '--'
    }

    function formatTradeShares(value) {
      const num = Number(value)
      if (!Number.isFinite(num)) return '--'
      return activeStrategy.value?.key === 'target_profit_plan' ? String(Math.floor(num)) : num.toFixed(4)
    }

    function formatPercent(value) {
      if (value == null) return '--'
      const num = Number(value)
      return Number.isFinite(num) ? `${num.toFixed(2)}%` : '--'
    }

    function returnClass(value) {
      const num = Number(value)
      if (!Number.isFinite(num) || num === 0) return ''
      return num > 0 ? 'positive' : 'negative'
    }

    onMounted(() => {
      window.addEventListener('resize', resizeChart)
    })

    onUnmounted(() => {
      runId++
      window.removeEventListener('resize', resizeChart)
      if (chartInstance) chartInstance.dispose()
    })

    function resizeChart() {
      if (chartInstance) chartInstance.resize()
    }

    return {
      today,
      currentFundCode,
      currentFundName,
      selectedStrategy,
      activeStrategy,
      strategyCards,
      targetPlanAuto,
      form,
      loading,
      error,
      result,
      chartEl,
      chartType,
      metricRows,
      currentPage,
      paginatedTrades,
      totalPages,
      handleStrategyCard,
      exportTrades,
      applyTargetPlanPreset,
      selectStrategy,
      handleFundSelected,
      changeFund,
      resetParams,
      runBacktest,
      formatMoney,
      formatNumber,
      formatTradeShares,
      formatPercent,
      returnClass
    }
  }
}
</script>

<style scoped src="./backtest.css"></style>
