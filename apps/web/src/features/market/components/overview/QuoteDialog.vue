<template>
  <dialog
    ref="dialog"
    class="ui-card"
    aria-labelledby="quote-title"
    @close="$emit('close')"
    @click.self="dialog.close()"
  >
    <div>
      <header>
        <h2 id="quote-title">{{ quote.name }} · {{ quote.code }}</h2>
        <strong :class="direction(quote.pct)"
          >{{ quote.price?.toFixed(2) }}　{{ signed(quote.change) }}　{{ signed(quote.pct) }}%</strong
        >
        <button class="ui-btn" @click="dialog.close()">关闭</button>
      </header>
      <p>
        {{ quote.source }} ·
        {{
          quote.stale
            ? '缓存'
            : quote.interval === '5m'
              ? '最新 5 分钟线起点'
              : quote.interval
                ? '日线起点'
                : '报价'
        }}
        {{
          quote.as_of ? new Date(quote.as_of).toLocaleString('zh-CN', { timeZone: quote.zone }) : '时间未知'
        }}（当地时间）
      </p>
      <VChart v-if="quote.points.length > 1" :option="option" autoresize style="height: 280px" />
      <p v-else>该交易日没有可用的分时数据。</p>
      <footer v-if="quote.points.length > 1">
        分时来源 {{ quote.chart_source || quote.source }} ·
        {{
          quote.chart_source || quote.source === 'Yahoo Finance'
            ? '5 分钟采样'
            : '多周期开盘点与最新价，稀疏采样'
        }}
        · {{ quote.points.length }} 个点
      </footer>
    </div>
  </dialog>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue'
import VChart from 'vue-echarts'
import { useIsDark, getChartPalette } from '../../../../shared/chartTheme'
import { clock, direction, signed } from './feed'
const props = defineProps({ quote: Object, international: Boolean })
defineEmits(['close'])
const dialog = ref(null)
onMounted(() => dialog.value.showModal())
const dark = useIsDark()
const option = computed(() => {
  const p = getChartPalette(dark.value)
  const q = props.quote
  const color = q.pct > 0 !== props.international ? p.up : p.down
  return {
    animation: false,
    grid: { top: 20, left: 70, right: 35, bottom: 35 },
    tooltip: { trigger: 'axis', confine: true, valueFormatter: (n) => n.toFixed(2) },
    xAxis: {
      type: 'category',
      data: q.points.map((pt) => clock(pt[0] * 1000, q.zone)),
      boundaryGap: false,
      axisLabel: { color: p.textSecondary }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { color: p.textSecondary },
      splitLine: { lineStyle: { color: p.splitLine } }
    },
    series: [
      {
        type: 'line',
        showSymbol: q.points.length < 10,
        data: q.points.map((pt) => pt[1]),
        color,
        areaStyle: { opacity: 0.07 }
      }
    ]
  }
})
</script>
<style scoped>
dialog {
  margin: auto;
  width: min(92vw, 700px);
  padding: 0;
  color: var(--text-primary);
  box-shadow: var(--shadow-modal);
}
dialog::backdrop {
  background: var(--bg-overlay);
}
button {
  margin-left: auto;
}
</style>
