<template>
  <UiCard
    title="资产配置"
    :meta="assetAllocation?.categories?.length ? `${assetAllocation.categories.length} 期` : ''"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <template #actions>
      <span v-if="hasLeverage" class="leverage-tag">占比超 100%</span>
      <SegmentedControl
        v-model="viewMode"
        :items="viewModes"
        aria-label="展示模式"
        size="xs"
      />
    </template>

    <div v-if="hasData" class="alloc-body">
      <div v-show="viewMode === 'chart'" ref="chartEl" class="alloc-chart"></div>
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>报告期</th>
              <th v-for="s in series" :key="s.name" class="text-right">{{ s.name }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(cat, idx) in tableRows" :key="cat.period">
              <td>{{ cat.period }}</td>
              <td v-for="s in series" :key="s.name" class="text-right">
                {{ formatValue(s.data[cat.idx], s.name) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无资产配置数据</div>
  </UiCard>
</template>

<script>
import { escapeHtml } from '../../../../shared/content'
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
  name: 'FundAssetAllocation',
  components: { UiCard, SegmentedControl },
  emits: ['expand'],
  props: {
    assetAllocation: { type: Object, default: () => ({}) },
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

    const cleanName = (name) => (name ? name.replace(/占净比$/, '') : name)

    const processedAllocation = computed(() => {
      const rawSeries = props.assetAllocation?.series || []
      const cats = props.assetAllocation?.categories || []
      if (!cats.length || !rawSeries.length) {
        return { categories: [], series: [], hasLeverage: false }
      }

      const cleanedSeries = rawSeries.map(s => ({
        ...s,
        name: cleanName(s.name),
        data: [...(s.data || [])]
      }))
      const pctSeries = cleanedSeries.filter(s => s.name !== '净资产')
      const netAssetIdx = cleanedSeries.findIndex(s => s.name === '净资产')
      const otherData = []
      let hasLeverage = false

      for (let i = 0; i < cats.length; i++) {
        if (pctSeries.some(s => s.data[i] == null)) {
          otherData.push(null)
          continue
        }
        let sum = 0
        for (const s of pctSeries) sum += parseFloat(s.data[i]) || 0
        if (sum > 100.01) {
          hasLeverage = true
          otherData.push(0)
        } else if (sum < 99.99) {
          otherData.push(parseFloat((100 - sum).toFixed(2)))
        } else {
          otherData.push(0)
        }
      }

      if (otherData.some(v => v > 0)) {
        const otherSeries = { name: '其他', type: null, data: otherData, yAxis: 0 }
        if (netAssetIdx >= 0) cleanedSeries.splice(netAssetIdx, 0, otherSeries)
        else cleanedSeries.push(otherSeries)
      }

      return { categories: cats, series: cleanedSeries, hasLeverage }
    })

    const categories = computed(() => processedAllocation.value.categories)
    const series = computed(() => processedAllocation.value.series)
    const hasData = computed(() => categories.value.length > 0 && series.value.length > 0)
    const hasLeverage = computed(() => processedAllocation.value.hasLeverage)

    const tableRows = computed(() =>
      categories.value.map((period, idx) => ({ period, idx })).reverse()
    )

    const formatValue = (value, name) => {
      if (value === null || value === undefined) return '--'
      return name === '净资产' ? `${value}亿` : `${value}%`
    }

    const buildOption = (dark) => {
      if (!hasData.value) return null
      const p = getChartPalette(dark)
      const barList = series.value.filter(s => s.name !== '净资产')
      const nonOtherNames = barList.filter(s => s.name !== '其他').map(s => s.name)
      const getBarColor = (name) => {
        if (name === '其他') return p.assetOther
        const idx = nonOtherNames.indexOf(name)
        return p.asset[(idx >= 0 ? idx : 0) % p.asset.length]
      }

      const barSeries = barList.map((serie, idx) => {
        const color = getBarColor(serie.name)
        const isTop = idx === barList.length - 1
        return {
          name: serie.name,
          type: 'bar',
          stack: 'total',
          barMaxWidth: 32,
          barWidth: categories.value.length > 16 ? '75%' : '48%',
          data: serie.data,
          itemStyle: {
            color,
            borderRadius: flatBarRadius(isTop),
            borderColor: p.surface,
            borderWidth: categories.value.length > 16 ? 0 : 1
          }
        }
      })

      const netAssetSerie = series.value.find(s => s.name === '净资产')
      const lineSeries = netAssetSerie ? [{
        name: '净资产',
        type: 'line',
        yAxisIndex: 1,
        smooth: false,
        data: netAssetSerie.data,
        symbol: 'circle',
        symbolSize: 5,
        itemStyle: { color: p.up, borderColor: p.surface, borderWidth: 1.5 },
        lineStyle: { width: 1.8, color: p.up }
      }] : []

      return {
        dataZoom: historyZoom(categories.value.length, dark),
        grid: { left: 6, right: 6, top: 20, bottom: categories.value.length > 8 ? 50 : 28, containLabel: true },
        tooltip: baseTooltip(dark, {
          axisPointer: { type: 'shadow', shadowStyle: { color: p.pointerShadow } },
          formatter: (params) => {
            let html = `<div style="font-weight:600;margin-bottom:4px;">${params[0].axisValue}</div>`
            params.forEach(item => {
              const unit = item.seriesName === '净资产' ? '亿' : '%'
              html += `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                <span>${item.marker} ${escapeHtml(item.seriesName)}</span>
                <strong>${item.value == null ? '—' : item.value + unit}</strong>
              </div>`
            })
            return html
          }
        }),
        legend: baseLegend(dark, {
          type: 'scroll',
          data: series.value.map(s => s.name)
        }),
        xAxis: {
          type: 'category',
          data: categories.value,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark)
        },
        yAxis: [
          {
            type: 'value',
            axisLabel: baseAxisLabel(dark, { formatter: '{value}%' }),
            splitLine: baseSplitLine(dark)
          },
          {
            type: 'value',
            position: 'right',
            axisLabel: baseAxisLabel(dark, { formatter: '{value}亿' }),
            splitLine: { show: false }
          }
        ],
        series: [...barSeries, ...lineSeries]
      }
    }

    useEChart(chartEl, buildOption, [viewMode, () => props.assetAllocation])

    return {
      chartEl,
      viewMode,
      viewModes,
      series,
      hasData,
      hasLeverage,
      tableRows,
      formatValue
    }
  }
}
</script>

<style scoped>
.leverage-tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 7px;
  border-radius: var(--radius-sm);
  background: var(--warning-soft);
  color: var(--warning);
  font-size: 11px;
  font-weight: 600;
}

.alloc-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.alloc-chart {
  flex: 1;
  width: 100%;
  min-height: 210px;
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
