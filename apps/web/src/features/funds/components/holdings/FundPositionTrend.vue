<template>
  <UiCard
    :title="title"
    :expandable="expandable" :expanded="isExpanded" @expand="$emit('expand', view)"
  >
    <template #actions>
      <SegmentedControl v-if="modes.length > 1" v-model="view" :items="modes" aria-label="展示模式" size="xs" />
    </template>
    <template v-if="view === 'chart' && chartable">
      <div class="latest">
        <strong>{{ estimated ? latest.value.toFixed(2) + '%' : signed(latest.delta) + ' 亿元' }}</strong>
        <span v-if="estimated && latest.delta != null" :class="tone(latest.delta)" title="较上一次估算">
          {{ signed(latest.delta) }} 个百分点
        </span>
        <span>{{ latest.date }}</span>
      </div>
      <div ref="chartEl" class="trend-chart"></div>
    </template>
    <DetailTable v-else-if="view === 'positions'" title="股票仓位估算" :rows="daily" primary="value"
      :columns="[['date','日期'],['value','估算仓位','ratio'],['delta','较上次 / 点','delta']]" />
    <DetailTable v-else-if="scale.length" class="scale-details" title="规模变动" :rows="scale" primary="value"
      :columns="[['date','报告期'],['value','规模(亿)','number'],['mom','环比','heat'],['delta','增减(亿)','delta']]" />
    <div v-else class="empty-wrap">暂无仓位或规模数据</div>
  </UiCard>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import DetailTable from '../../../../shared/tables/DetailTable.vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel, baseSplitLine, baseTooltip, flatBarRadius, getChartPalette, historyZoom, useEChart,
} from '../../../../shared/chartTheme'
import { positionHistory, scaleHistory } from './history'

defineEmits(['expand'])
const props = defineProps({
  initialView: String,
  positions: Array,
  fluctuationScale: Object,
  expandable: Boolean,
  isExpanded: Boolean,
})
const daily = computed(() => positionHistory(props.positions))
const scale = computed(() => scaleHistory(props.fluctuationScale))
const estimated = computed(() => daily.value.length >= 2)
const chartRows = computed(() => estimated.value ? daily.value : scale.value.slice(1))
const latest = computed(() => chartRows.value.at(-1))
const chartable = computed(() => estimated.value || chartRows.value.some(row => row.delta != null))
const modes = computed(() => [
  ...(chartable.value ? [{ label: '图表', value: 'chart' }] : []),
  ...(daily.value.length ? [{ label: '仓位', value: 'positions' }] : []),
  ...(scale.value.length ? [{ label: '规模', value: 'scale' }] : []),
])
const view = ref()
watch(modes, items => { view.value = items.find(item => item.value === props.initialView)?.value ?? items[0]?.value }, { immediate: true })
const title = computed(() => {
  if (view.value === 'scale') return '规模明细'
  if (view.value === 'positions' || estimated.value) return '股票仓位估算'
  return chartable.value ? '规模增减额' : '仓位与规模'
})
const chartEl = ref(null)
const signed = n => n == null ? '—' : (n > 0 ? '+' : '') + n.toFixed(2)
const tone = n => n > 0 ? 'ui-text-up' : n < 0 ? 'ui-text-down' : ''

useEChart(chartEl, dark => {
  const p = getChartPalette(dark)
  const rows = chartRows.value
  const line = estimated.value
  return {
    dataZoom: historyZoom(rows.length, dark, 4),
    grid: { left: 4, right: line ? 18 : 26, top: 16, bottom: rows.length > 8 ? 30 : 8, containLabel: true },
    tooltip: baseTooltip(dark, {
      renderMode: 'richText',
      formatter: params => {
        const row = rows[params[0]?.dataIndex]
        if (!row) return ''
        return line
          ? `${row.date}\n估算仓位  ${row.value.toFixed(2)}%\n较上次  ${signed(row.delta)} 个百分点`
          : `${row.date}\n规模增减  ${signed(row.delta)} 亿元\n期末规模  ${row.value ?? '—'} 亿元`
      },
    }),
    xAxis: {
      type: 'category', data: rows.map(row => row.date), boundaryGap: !line,
      axisTick: { show: false }, axisLine: { lineStyle: { color: p.axisLine } },
      axisLabel: baseAxisLabel(dark, { hideOverlap: true, formatter: date => line ? date.slice(5) : date.slice(0, 7) }),
    },
    yAxis: {
      type: 'value', scale: line, splitNumber: 4,
      axisLabel: baseAxisLabel(dark, { formatter: line ? '{value}%' : '{value}亿' }),
      splitLine: baseSplitLine(dark),
    },
    series: [line ? {
      name: '估算仓位', type: 'line', step: 'end', showSymbol: false,
      data: rows.map(row => row.value), color: p.primary, areaStyle: { opacity: 0.08 },
    } : {
      name: '规模增减', type: 'bar', barMaxWidth: 32,
      data: rows.map(({ delta }) => ({
        value: delta, itemStyle: { color: delta < 0 ? p.down : p.up, borderRadius: flatBarRadius(delta >= 0) },
      })),
    }],
  }
}, [chartRows, view])
</script>

<style scoped>
.scale-details :deep(th),
.scale-details :deep(td) { padding-inline: 4px; }
.scale-details :deep(:is(th,td):first-child) { padding-left: 7px; }
.scale-details :deep(:is(th,td):last-child) { padding-right: 12px; }
.scale-details :deep(.performance span) { min-width: 0; }
.scale-details :deep(.track) { width: 100%; }
@container (max-width: 335px) {
  .scale-details :deep(table) { font-size: 11px; }
}

.latest {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  color: var(--text-secondary);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.latest strong { font-size: 19px; color: var(--text-primary); }
.latest span:last-child { margin-left: auto; }
.trend-chart { flex: 1; min-height: 150px; }
.empty-wrap { margin: auto; color: var(--text-tertiary); font-size: 13px; }
</style>
