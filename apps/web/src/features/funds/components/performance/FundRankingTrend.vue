<template>
  <UiCard
    title="同类排名走势"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <template #actions>
      <SegmentedControl
        v-model="selectedRange"
        :items="timeRanges"
        aria-label="排名时间范围"
        size="xs"
      />
      <SegmentedControl
        v-model="viewMode"
        :items="viewModes"
        aria-label="展示模式"
        size="xs"
      />
    </template>

    <div v-if="hasRankingData" class="ranking-body">
      <div v-show="viewMode === 'chart'" ref="rankingChartEl" class="ranking-chart"></div>
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>日期</th>
              <th class="text-right">排名</th>
              <th class="text-right">同类总数</th>
              <th class="text-right">击败同类</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, index) in recentRankings" :key="index">
              <td>{{ item.dateFormatted }}</td>
              <td class="text-right">{{ item.rank }}/{{ item.total_funds }}</td>
              <td class="text-right">{{ item.total_funds }}</td>
              <td class="text-right" :class="getPercentClass(defeatPct(item))">
                {{ defeatPct(item).toFixed(2) }}%
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无同类排名数据</div>
  </UiCard>
</template>

<script>
import { ref, computed } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel,
  baseSplitLine,
  baseTooltip,
  getChartPalette,
  useEChart
} from '../../../../shared/chartTheme'

export default {
  name: 'FundRankingTrend',
  components: { UiCard, SegmentedControl },
  emits: ['expand'],
  props: {
    rateInSimilarType: { type: Array, default: () => [] },
    rateInSimilarPercent: { type: Array, default: () => [] },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
  },
  setup(props) {
    const rankingChartEl = ref(null)
    const selectedRange = ref('1y')
    const viewMode = ref('chart')

    const timeRanges = [
      { label: '近1年', value: '1y' },
      { label: '近3年', value: '3y' },
      { label: '全部', value: 'all' }
    ]

    const viewModes = [
      { label: '图表', value: 'chart' },
      { label: '明细', value: 'table' }
    ]

    const hasRankingData = computed(
      () => Array.isArray(props.rateInSimilarType) && props.rateInSimilarType.length > 0
    )

    const formatDate = (ts) => new Date(ts).toLocaleDateString('zh-CN')

    const combinedData = computed(() => {
      if (!hasRankingData.value) return []
      const percentMap = new Map()
      props.rateInSimilarPercent?.forEach(item => {
        if (item.date !== undefined) percentMap.set(item.date, item.position_percentage)
        else if (Array.isArray(item)) percentMap.set(item[0], item[1])
      })
      const merged = props.rateInSimilarType.map(item => {
        if (item.date !== undefined) {
          return {
            x: new Date(item.date).getTime(),
            rank: item.rank,
            total_funds: item.total_funds,
            dateFormatted: item.date,
            percent: percentMap.get(item.date) ?? 0
          }
        }
        return {
          x: item.x,
          rank: item.y,
          total_funds: item.sc,
          dateFormatted: formatDate(item.x),
          percent: percentMap.get(item.x) ?? 0
        }
      })
      return merged.slice().sort((a, b) => a.x - b.x)
    })

    const filteredData = computed(() => {
      if (!combinedData.value.length) return []
      const now = new Date()
      let startDate = new Date(0)
      if (selectedRange.value === '1y') startDate = new Date(now.getFullYear() - 1, now.getMonth(), now.getDate())
      else if (selectedRange.value === '3y') startDate = new Date(now.getFullYear() - 3, now.getMonth(), now.getDate())
      return combinedData.value.filter(item => item.x >= startDate.getTime())
    })

    const recentRankings = computed(() => filteredData.value.slice(-12).reverse())

    const defeatPct = (item) =>
      item?.total_funds ? (1 - item.rank / item.total_funds) * 100 : 0

    const getPercentClass = (val) => {
      if (val >= 75) return 'ui-text-up'
      if (val < 25) return 'ui-text-down'
      return ''
    }

    const buildOption = (dark) => {
      if (!hasRankingData.value || !filteredData.value.length) return null
      const p = getChartPalette(dark)
      const percentData = filteredData.value.map(item => [item.x, item.percent])
      return {
        grid: { left: 10, right: 56, top: 14, bottom: 10, containLabel: true },
        tooltip: baseTooltip(dark, {
          formatter: (params) => {
            const item = filteredData.value[params[0].dataIndex]
            if (!item) return ''
            const defeated = defeatPct(item).toFixed(2)
            return `
              <div style="font-weight:600;margin-bottom:4px;">${item.dateFormatted}</div>
              <div>排名: <strong>${item.rank} / ${item.total_funds}</strong></div>
              <div>击败同类: <strong>${defeated}%</strong></div>
            `
          }
        }),
        xAxis: {
          type: 'time',
          boundaryGap: false,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark)
        },
        yAxis: {
          type: 'value',
          inverse: true,
          min: 0,
          max: 100,
          splitLine: baseSplitLine(dark),
          axisLabel: baseAxisLabel(dark, { formatter: '{value}%' })
        },
        series: [{
          name: '同类排名',
          type: 'line',
          data: percentData,
          smooth: false,
          showSymbol: false,
          symbol: 'circle',
          symbolSize: 5,
          lineStyle: { width: 2, color: p.primary },
          itemStyle: { color: p.primary },
          areaStyle: { color: p.primarySoft },
          markLine: {
            silent: true,
            symbol: 'none',
            label: {
              position: 'end',
              distance: 8,
              color: p.textMuted,
              fontSize: 10.5
            },
            lineStyle: { type: 'dashed', width: 1, color: p.muted },
            data: [
              { yAxis: 25, label: { formatter: '前25%' } },
              { yAxis: 50, label: { formatter: '前50%' } },
              { yAxis: 75, label: { formatter: '后25%' } }
            ]
          }
        }]
      }
    }

    useEChart(rankingChartEl, buildOption, [
      selectedRange,
      viewMode,
      () => props.rateInSimilarType,
      () => props.rateInSimilarPercent
    ])

    return {
      rankingChartEl,
      hasRankingData,
      recentRankings,
      defeatPct,
      getPercentClass,
      timeRanges,
      selectedRange,
      viewModes,
      viewMode
    }
  }
}
</script>

<style scoped>
.ranking-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.ranking-chart {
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
