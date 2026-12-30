<script setup>
import { computed, ref } from 'vue'
import { baseAxisLabel, baseSplitLine, baseTooltip, useEChart } from '../../../shared/chartTheme'
const props = defineProps({ profiles: Array })
const costs = [['management', '管理费'], ['custody', '托管费'], ['sales_service', '销售服务费']]
const pct = n => n == null ? '—' : n.toFixed(2) + '%'
const rows = computed(() => props.profiles.map(f => {
  const parts = costs.map(([key]) => f.fees[key])
  const total = parts.every(Number.isFinite) ? parts.reduce((a, b) => a + b, 0) : null
  const date = Object.keys(f.assets).sort().at(-1)
  return { ...f, total, parts, date, size: f.assets[date] }
}))
const maxFee = computed(() => Math.max(.001, ...rows.value.map(f => f.parts.reduce((a,b) => a + (b || 0), 0))))
const dates = computed(() => [...new Set(rows.value.flatMap(f => Object.keys(f.assets)))].sort().slice(-8))
const plot = ref(null)
useEChart(plot, dark => ({
  grid: { top: 10, bottom: 5, left: 0, right: 12, containLabel: true },
  xAxis: { type: 'category', data: dates.value, axisLabel: baseAxisLabel(dark, { hideOverlap: true }) },
  yAxis: { type: 'value', axisLabel: baseAxisLabel(dark), splitLine: baseSplitLine(dark) },
  tooltip: baseTooltip(dark, { renderMode: 'richText', valueFormatter: n => n == null ? '—' : n + ' 亿元' }),
  series: rows.value.map(f => ({ type: 'line', color: f.color, name: f.name, symbolSize: 7,
    data: dates.value.map(date => f.assets[date] ?? null) }))
}), [rows])
</script>

<template>
  <div class="split">
    <div>
      <h3>净资产规模（亿元）</h3>
      <p>最近八个披露期，缺失期保留空白</p>
      <div v-if="dates.length" ref="plot" class="history"></div>
      <p v-else>暂无净资产规模披露</p>
      <div v-for="f in rows" :key="f.code" class="line size" :style="{ '--fund': f.color }">
        <span class="fund-label">{{ f.name }}</span><small>{{ f.date }}</small>
        <b>{{ f.size?.toFixed(2) ?? '—' }}</b>
      </div>
    </div>
    <div>
      <h3>年度持有费率</h3>
      <p>管理费、托管费和销售服务费合计。申赎费单列上限，实际费率视渠道和持有期而定。</p>
      <div v-for="f in rows" :key="f.code" class="fee" :style="{ '--fund': f.color }">
        <div class="line"><strong class="fund-label">{{ f.name }}</strong><b>{{ pct(f.total) }}</b></div>
        <div class="stack">
          <i v-for="(part, i) in f.parts" :key="i" :class="'part' + i" :style="{width: (part || 0) / maxFee * 100 + '%'}"></i>
        </div>
        <div class="key">
          <span v-for="([, label], i) in costs" :key="label"><i :class="'part' + i"></i>{{ label }} {{ pct(f.parts[i]) }}</span>
        </div>
        <small>最高申购 {{ pct(f.fees.subscription_max) }}　最高赎回 {{ pct(f.fees.redemption_max) }}</small>
      </div>
    </div>
  </div>
</template>

<style scoped>
.history { height: 235px; }
.fee, .size { padding: 14px 0; border-top: 1px solid var(--border-default); }
.size small { margin-left: auto; }
small { font-size: 12px; color: var(--text-secondary); }
b { font-size: 17px; }
.stack { display: flex; height: 14px; border-radius: 4px; overflow: hidden; background: var(--bg-muted); margin: 12px 0; }
.part0 { background: #525b88; }
.part1 { background: #9ea8cc; }
.part2 { background: #cb79a5; }
.key { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-bottom: 8px; font-size: 12px; }
.key i { display: inline-block; height: 8px; width: 8px; border-radius: 2px; margin-right: 5px; }
</style>
