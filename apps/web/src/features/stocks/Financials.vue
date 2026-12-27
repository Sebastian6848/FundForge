<template>
  <section id="stock-panel-financials" class="ui-card statements">
    <div class="row">
      <div class="identity">
        <h3>财务报表</h3>
        <span class="meta">{{ source(report.response.value?.source) }}</span>
      </div>
      <div class="tools">
        <SegmentedControl v-model="period" :items="periods" aria-label="报表周期" />
        <SegmentedControl v-model="view" :items="views" aria-label="报表视图" />
      </div>
    </div>
    <div class="row ranges">
      <div class="tools">
        <button
          v-for="(label, key) in labels"
          :key="key"
          :aria-pressed="section === key"
          @click="section = key"
        >
          {{ label }}
        </button>
      </div>
      <span v-if="rows.length">金额单位：亿 {{ rows[0].currency }} · 每股指标除外</span>
    </div>
    <DataStatus :resource="report" />
    <template v-if="rows.length">
      <div
        v-show="view === 'chart'"
        ref="plot"
        class="report-plot"
        role="img"
        :aria-label="labels[section] + '主要指标趋势'"
      ></div>
      <div v-if="view === 'table'" class="scroll">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>报告期末</th>
              <th v-for="r in rows" :key="r.period_end">{{ r.period_end }}<br />{{ r.currency }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="[key, label] of fields" :key="key">
              <td>{{ label }}</td>
              <td v-for="r in rows" :key="r.period_end" :title="String(r[section][key] ?? '')">
                {{ amount(r[section][key], key) }}
              </td>
            </tr>
            <tr>
              <td>披露日期</td>
              <td v-for="r in rows" :key="r.period_end">{{ r.reported_at || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
<script setup>
import { computed, ref } from 'vue'
import { useEChart, getChartPalette, baseTooltip } from '../../shared/chartTheme'
import SegmentedControl from '../../shared/components/SegmentedControl.vue'
import DataStatus from './DataStatus.vue'
import { useStockData, source, choices, fmt, price } from './api'

const props = defineProps({ code: String, refresh: Number })
const labels = { income: '利润表', balance_sheet: '资产负债表', cash_flow: '现金流量表' }
const metrics = {
  income: {
    revenue: '营业收入',
    operating_income: '营业利润',
    net_income: '净利润',
    cost_of_revenue: '营业成本',
    gross_profit: '毛利润',
    pretax_income: '税前利润',
    income_tax: '所得税',
    research_and_development: '研发费用',
    ebitda: 'EBITDA',
    basic_eps: '基本每股收益',
    diluted_eps: '稀释每股收益'
  },
  balance_sheet: {
    total_assets: '总资产',
    total_liabilities: '总负债',
    equity: '股东权益',
    current_assets: '流动资产',
    current_liabilities: '流动负债',
    cash: '现金及等价物',
    inventory: '存货',
    receivables: '应收账款',
    long_term_debt: '长期债务',
    total_debt: '总债务'
  },
  cash_flow: {
    operating_cash_flow: '经营现金流',
    investing_cash_flow: '投资现金流',
    financing_cash_flow: '筹资现金流',
    capital_expenditure: '资本支出',
    free_cash_flow: '自由现金流',
    dividends_paid: '已付股利',
    net_cash_change: '现金净变动'
  }
}
const plot = ref()
const section = ref('income')
const period = ref('annual')
const view = ref('chart')
const periods = choices({
  annual: '年报',
  quarterly: '单季',
  ...(/^(?:sh|sz|bj|hk)?\d{4,6}(?:\.(?:sh|ss|sz|bj|hk))?$/i.test(props.code) ? { ytd: '年内累计' } : {})
})
const views = choices({ chart: '图表', table: '明细' })
const report = useStockData(props, 'financials', () => ({
  period: period.value,
  statement: section.value,
  limit: 8
}))
const rows = computed(() => report.response.value?.data || [])
const fields = computed(() =>
  Object.entries(metrics[section.value]).filter(([k]) =>
    rows.value.some((r) => r[section.value]?.[k] != null)
  )
)
const amount = (n, key) => (n == null ? '—' : key.endsWith('eps') ? price(n) : fmt(n / 1e8))
useEChart(
  plot,
  (dark) => {
    const p = getChartPalette(dark)
    const data = [...rows.value].reverse()
    if (!data.length) return null
    const mixed = new Set(data.map((r) => r.currency)).size > 1
    if (mixed)
      return {
        title: {
          text: '报告币种有变化，请切换明细逐期查阅',
          textStyle: { color: p.textSecondary, fontSize: 13 }
        }
      }
    return {
      animation: false,
      color: [p.primary, p.primaryLight, p.secondary],
      tooltip: baseTooltip(dark, { valueFormatter: (n) => fmt(n) + ' 亿 ' + data[0].currency }),
      legend: { top: 4, textStyle: { color: p.textSecondary }, itemWidth: 12, itemHeight: 10 },
      grid: { top: 45, left: 8, right: 12, bottom: 10, containLabel: true },
      xAxis: {
        type: 'category',
        data: data.map((r) => r.period_end),
        axisLabel: { color: p.textSecondary },
        axisLine: { lineStyle: { color: p.axisLine } }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: p.textSecondary },
        splitLine: { lineStyle: { color: p.splitLine } }
      },
      series: fields.value
        .filter(([k]) => !k.endsWith('eps'))
        .slice(0, 3)
        .map(([key, name]) => ({
          type: 'bar',
          name,
          barMaxWidth: 36,
          itemStyle: { borderRadius: [3, 3, 0, 0] },
          data: data.map((r) => (r[section.value][key] == null ? null : r[section.value][key] / 1e8))
        }))
    }
  },
  [rows, section, view]
)
</script>
