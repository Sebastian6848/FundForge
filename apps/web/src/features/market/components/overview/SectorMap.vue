<template>
  <section class="ui-card">
    <header>
      <h2>行业热力图</h2>
      <SegmentedControl v-model="market" :items="markets" aria-label="热力图市场" />
      <button class="ui-btn" @click="table = !table">{{ table ? '热力图' : '明细' }}</button>
    </header>
    <template v-if="rows.length">
      <div class="legend">
        <span>{{ count }} 只 · 按总市值分配面积</span>
        <i
          v-for="n in [-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3]"
          :key="n"
          :style="{ background: tone(n).fill, color: tone(n).ink }"
          >{{ n > 0 ? '+' : '' }}{{ n }}%</i
        >
      </div>
      <SectorDetails
        v-if="table"
        :key="market"
        :rows="ranked"
        :total="total"
        :mainland="market === 'cn'"
        @choose="chosen = $event"
      />
      <VChart v-else :option="option" autoresize class="map" @click="choose" />
      <div v-if="selected" class="leaders">
        <strong>{{ selected.name }}</strong>
        <span>上涨 {{ selected.gainers }}/{{ selected.count }}</span>
        <RouterLink
          v-for="s in selected.movers"
          :key="s.code"
          :to="{ name: 'stock', params: { code: s.code } }"
          >{{ s.name }} <b :class="direction(s.pct)">{{ signed(s.pct) }}%</b></RouterLink
        >
      </div>
      <footer>
        TradingView · {{ new Date(result.captured_at).toLocaleString('zh-CN') }} 采集
        {{ result.stale || failed ? '· 缓存' : '' }}
      </footer>
    </template>
    <p v-else class="pending">
      {{ loading ? '正在汇总行业市值…' : '热力图暂不可用' }}
      <button v-if="!loading" class="ui-btn" @click="refresh">重试</button>
    </p>
  </section>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import SectorDetails from './SectorDetails.vue'
import VChart from 'vue-echarts'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import { useIsDark } from '../../../../shared/chartTheme'
import { marketAPI } from '../../api'
import { useFeed, direction, signed } from './feed'
const props = defineProps({ international: Boolean })
const market = ref('cn')
const table = ref(false)
const markets = [
  { value: 'cn', label: 'A 股' },
  { value: 'sp500', label: '标普 500' },
  { value: 'adr', label: '中概股' }
]
const feeds = Object.fromEntries(
  markets.map(({ value }) => [value, useFeed(() => marketAPI.heatmap(value), 300000)])
)
const result = computed(() => feeds[market.value].result.value)
const failed = computed(() => feeds[market.value].failed.value)
const loading = computed(() => feeds[market.value].loading.value)
const refresh = () => feeds[market.value].refresh()
const rows = computed(() => result.value?.data || [])
const total = computed(() => rows.value.reduce((v, r) => v + r.cap, 0))
const count = computed(() => rows.value.reduce((v, r) => v + r.count, 0))
const ranked = computed(() => [...rows.value].sort((a, b) => b.pct - a.pct))
const chosen = ref('')
watch(market, () => {
  chosen.value = ''
})
const selected = computed(() => rows.value.find((r) => r.name === chosen.value) || rows.value[0])
const choose = (event) => {
  chosen.value = event.name
}
const dark = useIsDark()
// Fixed thresholds keep the same move comparable across markets.
const rose = ['#fae9e6', '#f6d2cb', '#efb2aa', '#e89490', '#cf7478', '#b45c66', '#994c59']
const jade = ['#e3f3ed', '#c6e8dc', '#9edac4', '#78c6af', '#55ac96', '#36816f', '#286757']
function tone(n) {
  if (Math.abs(n) < 0.005) return { fill: '#e6eaf0', ink: '#38465b' }
  const index = [0.25, 0.5, 1, 1.5, 2, 3].filter((limit) => Math.abs(n) >= limit).length
  const positive = (props.international ? -n : n) > 0
  return {
    fill: (positive ? rose : jade)[index],
    ink: index >= 5 ? '#fff' : positive ? '#411c26' : '#103830'
  }
}
const option = computed(() => ({
  animation: false,
  tooltip: {
    confine: true,
    renderMode: 'richText',
    formatter: ({ data: d }) =>
      d.name +
      '  ' +
      signed(d.pct) +
      '%\n市值占比 ' +
      ((100 * d.value) / total.value).toFixed(2) +
      '%\n上涨 ' +
      d.gainers +
      ' / ' +
      d.count
  },
  series: [
    {
      type: 'treemap',
      animation: false,
      roam: false,
      nodeClick: false,
      breadcrumb: { show: false },
      top: 0,
      bottom: 0,
      left: 0,
      right: 0,
      visibleMin: 0,
      label: {
        show: true,
        fontWeight: 600,
        fontSize: 12,
        lineHeight: 18,
        align: 'center',
        position: 'inside',
        formatter: ({ data: d }) => d.name + '\n' + signed(d.pct) + '%'
      },
      itemStyle: { gapWidth: 2, borderWidth: 0, borderColor: dark.value ? '#131a26' : '#fff' },
      data: rows.value.map((r) => {
        const { fill, ink } = tone(r.pct)
        return {
          name: r.name,
          pct: r.pct,
          count: r.count,
          gainers: r.gainers,
          value: r.cap,
          label: { color: ink },
          itemStyle: { color: fill },
          emphasis: { itemStyle: { color: fill, borderColor: ink, borderWidth: 2 }, label: { color: ink } }
        }
      })
    }
  ]
}))
</script>
<style scoped>
header .ui-btn {
  margin-left: auto;
}
.pending {
  min-height: 400px;
}
.map {
  width: calc(100% - 28px);
  height: 320px;
  margin: 0 14px;
}
.legend,
.leaders {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  padding: 0 15px 12px;
  font-size: 11px;
  color: var(--text-secondary);
}
.legend span {
  margin-right: auto;
}
i {
  padding: 3px 5px;
  font-style: normal;
  font-weight: 600;
}
.leaders a {
  color: var(--text-primary);
  overflow-wrap: anywhere;
  text-decoration: none;
}
.leaders a:hover {
  text-decoration: underline;
}
.leaders {
  padding: 12px 15px 0;
  gap: 10px;
}
@container (max-width:520px) {
  .legend span {
    width: 100%;
    margin-bottom: 5px;
  }
  .map {
    height: 380px;
  }
}
</style>
