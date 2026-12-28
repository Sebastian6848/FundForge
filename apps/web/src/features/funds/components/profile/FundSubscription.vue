<template>
  <UiCard
    title="申购赎回情况"
    :meta="subscriptionRedemption?.categories?.length ? `亿份 · ${subscriptionRedemption.categories.length} 期` : ''"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <template #actions>
      <SegmentedControl
        v-model="viewMode"
        :items="viewModes"
        aria-label="展示模式"
        size="xs"
      />
    </template>

    <div v-if="hasRedemptionData" class="sub-body">
      <div v-show="viewMode === 'chart'" ref="chartEl" class="sub-chart"></div>
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>日期</th>
              <th class="text-right">期间申购</th>
              <th class="text-right">期间赎回</th>
              <th class="text-right">净申购</th>
              <th class="text-right">总份额</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in tableData" :key="item.date">
              <td>{{ item.date }}</td>
              <td class="text-right ui-text-up">{{ item.buy }}</td>
              <td class="text-right ui-text-down">{{ item.sell }}</td>
              <td class="text-right" :class="{ 'ui-text-up': item.netBuy > 0, 'ui-text-down': item.netBuy < 0 }">
                {{ item.netBuy }}
              </td>
              <td class="text-right">{{ item.total }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无申购赎回数据</div>
  </UiCard>
</template>

<script>
import { ref, computed } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel,
  baseLegend,
  baseSplitLine,
  baseTooltip,
  flatBarRadius,
  getChartPalette,
  historyZoom,
  useEChart
} from '../../../../shared/chartTheme'

export default {
  name: 'FundSubscription',
  components: { UiCard, SegmentedControl },
  emits: ['expand'],
  props: {
    subscriptionRedemption: { type: Object, default: () => ({}) },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
  },
  setup(props) {
    const chartEl = ref(null)
    const viewMode = ref('chart')
    const viewModes = [
      { label: '图表', value: 'chart' },
      { label: '明细', value: 'table' }
    ]

    const hasRedemptionData = computed(() => {
      const series = props.subscriptionRedemption?.series
      return Array.isArray(series) && series.length > 0
    })

    const tableData = computed(() => {
      const categories = props.subscriptionRedemption?.categories || []
      const series = props.subscriptionRedemption?.series || []
      const buyData = series.find(s => s.name === '期间申购')?.data || []
      const sellData = series.find(s => s.name === '期间赎回')?.data || []
      const totalData = series.find(s => s.name === '总份额')?.data || []
      const format = value => value == null ? '—' : Number(value).toFixed(2)
      return categories.map((date, idx) => {
        const buy = buyData[idx]
        const sell = sellData[idx]
        return {
          date,
          buy: format(buy),
          sell: format(sell),
          netBuy: buy == null || sell == null ? '—' : (buy - sell).toFixed(2),
          total: format(totalData[idx])
        }
      }).reverse()
    })

    const buildOption = (dark) => {
      if (!hasRedemptionData.value) return null
      const p = getChartPalette(dark)
      const categories = props.subscriptionRedemption?.categories || []
      const series = props.subscriptionRedemption?.series || []
      const buyData = series.find(s => s.name === '期间申购')?.data || []
      const sellData = series.find(s => s.name === '期间赎回')?.data || []
      const totalData = series.find(s => s.name === '总份额')?.data || []

      return {
        dataZoom: historyZoom(categories.length, dark),
        grid: { left: 8, right: 8, top: 20, bottom: categories.length > 8 ? 50 : 28, containLabel: true },
        tooltip: baseTooltip(dark, {
          axisPointer: { type: 'shadow', shadowStyle: { color: p.pointerShadow } }
        }),
        legend: baseLegend(dark, {
          data: ['期间申购', '期间赎回', '总份额']
        }),
        xAxis: {
          type: 'category',
          data: categories,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark)
        },
        yAxis: [
          {
            type: 'value',
            position: 'left',
            axisLabel: baseAxisLabel(dark),
            splitLine: baseSplitLine(dark)
          },
          {
            type: 'value',
            position: 'right',
            axisLabel: baseAxisLabel(dark),
            splitLine: { show: false }
          }
        ],
        series: [
          {
            name: '期间申购',
            type: 'bar',
            data: buyData,
            barMaxWidth: 24,
            barGap: '18%',
            itemStyle: {
              color: p.up,
              borderRadius: flatBarRadius(true)
            }
          },
          {
            name: '期间赎回',
            type: 'bar',
            data: sellData,
            barMaxWidth: 24,
            itemStyle: {
              color: p.down,
              borderRadius: flatBarRadius(true)
            }
          },
          {
            name: '总份额',
            type: 'line',
            smooth: false,
            yAxisIndex: 1,
            data: totalData,
            symbol: 'circle',
            symbolSize: 5,
            itemStyle: { color: p.primary, borderColor: p.surface, borderWidth: 1.5 },
            lineStyle: { width: 2, color: p.primary }
          }
        ]
      }
    }

    useEChart(chartEl, buildOption, [viewMode, () => props.subscriptionRedemption])

    return {
      chartEl,
      viewMode,
      viewModes,
      hasRedemptionData,
      tableData
    }
  }
}
</script>

<style scoped>
.sub-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.sub-chart {
  flex: 1;
  width: 100%;
  min-height: 220px;
}

.table-wrap {
  flex: 1;
  overflow: auto;
}

.empty-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-tertiary);
  font-size: 13px;
}
</style>
