<template>
  <UiCard
    title="持有人结构"
    :meta="holderStructure?.categories?.length ? `${holderStructure.categories.length} 期` : ''"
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

    <div v-if="hasData" class="holder-body">
      <div v-show="viewMode === 'chart'" ref="chartEl" class="holder-chart"></div>
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>时间</th>
              <th v-for="serie in series" :key="serie.name" class="text-right">
                {{ formatLegendName(serie.name) }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tableRows" :key="row.date">
              <td>{{ row.date }}</td>
              <td v-for="serie in series" :key="serie.name" class="text-right">
                {{ formatValue(serie.data[row.idx]) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无持有人结构数据</div>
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
  name: 'FundHolderStructure',
  components: { UiCard, SegmentedControl },
  emits: ['expand'],
  props: {
    holderStructure: { type: Object, default: () => ({}) },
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

    const categories = computed(() => props.holderStructure?.categories || [])
    const series = computed(() => props.holderStructure?.series || [])
    const hasData = computed(() => categories.value.length > 0 && series.value.length > 0)
    const tableRows = computed(() =>
      categories.value.map((date, idx) => ({ date, idx })).reverse()
    )

    const formatLegendName = (name) => (name ? name.replace(/比例/g, '') : '')
    const formatValue = (value) => (value === null || value === undefined ? '--' : `${Number(value).toFixed(2)}%`)

    const buildOption = (dark) => {
      if (!hasData.value) return null
      const p = getChartPalette(dark)
      const pickColor = (name) => {
        if (String(name).includes('机构')) return p.holder.institution
        if (String(name).includes('个人')) return p.holder.individual
        return p.holder.internal
      }

      const seriesData = series.value.map((serie, idx) => {
        const color = pickColor(serie.name)
        // Employee holdings overlap with individual holdings.
        if (serie.name.includes('内部')) {
          return { name: formatLegendName(serie.name), type: 'line', data: serie.data,
            symbolSize: 4, itemStyle: { color } }
        }
        const isTop = idx === 1
        return {
          name: formatLegendName(serie.name),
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

      return {
        dataZoom: historyZoom(categories.value.length, dark),
        grid: { left: 6, right: 8, top: 16, bottom: categories.value.length > 8 ? 50 : 28, containLabel: true },
        tooltip: baseTooltip(dark, {
          axisPointer: { type: 'shadow', shadowStyle: { color: p.pointerShadow } },
          formatter: (params) => {
            let html = `<div style="font-weight:600;margin-bottom:4px;">${params[0].axisValue}</div>`
            params.forEach(item => {
              const val = item.value == null ? '--' : `${Number(item.value).toFixed(2)}%`
              html += `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                <span>${item.marker} ${escapeHtml(item.seriesName)}</span>
                <strong>${val}</strong>
              </div>`
            })
            return html
          }
        }),
        legend: baseLegend(dark, {
          data: series.value.map(s => formatLegendName(s.name))
        }),
        xAxis: {
          type: 'category',
          data: categories.value,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark)
        },
        yAxis: {
          type: 'value',
          max: 100,
          axisLabel: baseAxisLabel(dark, { formatter: '{value}%' }),
          splitLine: baseSplitLine(dark)
        },
        series: seriesData
      }
    }

    useEChart(chartEl, buildOption, [viewMode, () => props.holderStructure])

    return {
      chartEl,
      viewMode,
      viewModes,
      series,
      hasData,
      tableRows,
      formatLegendName,
      formatValue
    }
  }
}
</script>

<style scoped>
.holder-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.holder-chart {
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
