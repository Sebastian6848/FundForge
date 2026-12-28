<template>
  <UiCard
    title="基金规模变动"
    :meta="fluctuationScale?.categories?.length ? `${fluctuationScale.categories.length} 期` : ''"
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

    <div v-if="hasData" class="scale-body">
      <div v-show="viewMode === 'chart'" ref="chartEl" class="scale-chart"></div>
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="ui-data-table">
          <thead>
            <tr>
              <th>日期</th>
              <th class="text-right">规模 (亿元)</th>
              <th class="text-right">环比变化</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tableRows" :key="row.date">
              <td>{{ row.date }}</td>
              <td class="text-right">{{ row.y }}</td>
              <td class="text-right" :class="getMomClass(row.mom)">{{ row.mom || '--' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无规模变动数据</div>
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
  flatBarRadius,
  getChartPalette,
  historyZoom,
  useEChart
} from '../../../../shared/chartTheme'

export default {
  name: 'FundScaleChange',
  components: { UiCard, SegmentedControl },
  emits: ['expand'],
  props: {
    fluctuationScale: { type: Object, default: () => ({}) },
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

    const categories = computed(() => props.fluctuationScale?.categories || [])
    const tableData = computed(() => props.fluctuationScale?.series || [])
    const hasData = computed(() => categories.value.length > 0 && tableData.value.length > 0)
    const tableRows = computed(() =>
      tableData.value.map((item, idx) => ({ date: categories.value[idx], ...item })).reverse()
    )

    const getMomClass = (mom) => {
      if (!mom || mom === '--') return ''
      const value = parseFloat(mom)
      return value > 0 ? 'ui-text-up' : value < 0 ? 'ui-text-down' : ''
    }

    const buildOption = (dark) => {
      if (!hasData.value) return null
      const p = getChartPalette(dark)
      return {
        dataZoom: historyZoom(categories.value.length, dark, 4),
        grid: { left: 6, right: 8, top: 28, bottom: categories.value.length > 8 ? 28 : 10, containLabel: true },
        tooltip: baseTooltip(dark, {
          axisPointer: { type: 'shadow', shadowStyle: { color: p.pointerShadow } },
          formatter: (params) => {
            const idx = params[0].dataIndex
            const mom = tableData.value[idx]?.mom || '--'
            return `
              <div style="font-weight:600;margin-bottom:4px;">${params[0].axisValue}</div>
              <div>规模: <strong>${params[0].value} 亿元</strong></div>
              <div>环比: <strong>${mom}</strong></div>
            `
          }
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
          axisLabel: baseAxisLabel(dark, { formatter: '{value}亿' }),
          splitLine: baseSplitLine(dark)
        },
        series: [{
          name: '基金规模',
          type: 'bar',
          barMaxWidth: 32,
          barWidth: '48%',
          data: tableData.value.map(item => item.y),
          itemStyle: {
            color: p.primary,
            borderRadius: flatBarRadius(true)
          },
          label: {
            show: categories.value.length <= 6,
            position: 'top',
            distance: 5,
            color: p.textSecondary,
            fontSize: 11,
            fontWeight: 600,
            formatter: '{c}'
          }
        }]
      }
    }

    useEChart(chartEl, buildOption, [viewMode, () => props.fluctuationScale])

    return {
      chartEl,
      viewMode,
      viewModes,
      hasData,
      tableRows,
      getMomClass
    }
  }
}
</script>

<style scoped>
.scale-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.scale-chart {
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
