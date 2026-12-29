<template>
  <component :is="expanded ? 'dialog' : 'section'" ref="panel" class="ui-card sector-map"
    aria-label="行业热力图" @cancel.prevent="toggleSize">
    <header>
      <h2>{{ expanded ? '细分行业热力图' : '行业热力图' }}</h2>
      <SegmentedControl v-model="market" :items="markets" aria-label="热力图市场" />
      <select v-if="expanded" v-model="sector" aria-label="按行业大类筛选">
        <option value="">全部大类（{{ rows.length }}）</option>
        <option v-for="r in rows" :key="r.name" :value="r.name">{{ r.name }}（{{ r.industries?.length || 0 }}）</option>
      </select>
      <div class="actions">
        <button v-if="!expanded" class="ui-btn" @click="table = !table">{{ table ? '热力图' : '明细' }}</button>
        <button v-if="!table" class="ui-btn" :disabled="!expanded && !rows.length" @click="toggleSize">
          {{ expanded ? '关闭' : '放大查看' }}
        </button>
      </div>
    </header>
    <template v-if="rows.length">
      <div class="legend">
        <span>{{ displayed.length }} 个{{ expanded ? '细分行业' : '行业' }} · {{ count }} 只 · 面积按涨跌幅绝对值分配</span>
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
        @choose="chosen = $event"
      />
      <p v-else-if="!displayed.length" class="pending">暂无细分行业数据</p>
      <p v-else-if="!moving.length" class="pending">所有行业均持平，可在明细中查看。</p>
      <div v-else class="plot" :style="{ '--tiles': moving.length }">
        <VChart :option="option" autoresize class="map" @click="choose" />
      </div>
      <div v-if="expanded && flat.length" class="flat-list">
        持平
        <button v-for="r in flat" :key="r.id" @click="chosen = r.id">{{ r.name }}</button>
      </div>
      <div v-if="selected" class="leaders">
        <strong>{{ selected.parent ? selected.parent + ' / ' : '' }}{{ selected.name }} <b :class="direction(selected.pct)">{{ signed(selected.pct) }}%</b></strong>
        <span>上涨 {{ selected.gainers }}/{{ selected.count }}</span>
        <RouterLink
          v-for="s in movers"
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
      {{ loading ? '正在汇总行业涨跌幅…' : '热力图暂不可用' }}
      <button v-if="!loading" class="ui-btn" @click="refresh">重试</button>
    </p>
  </component>
</template>
<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import SectorDetails from './SectorDetails.vue'
import VChart from 'vue-echarts'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import { useIsDark } from '../../../../shared/chartTheme'
import { marketAPI } from '../../api'
import { useFeed, direction, signed } from './feed'
const props = defineProps({ international: Boolean })
const market = ref('cn')
const table = ref(false)
const panel = ref()
const expanded = ref(false)
async function toggleSize() {
  expanded.value = !expanded.value
  await nextTick()
  if (expanded.value) panel.value.showModal()
  else panel.value.querySelector('.actions button:last-child')?.focus({ preventScroll: true })
}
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
const sector = ref('')
const displayed = computed(() => {
  if (!expanded.value) return rows.value
  return rows.value.filter(r => !sector.value || sector.value === r.name).flatMap(r =>
    (r.industries || []).map(group => ({
      ...group,
      parent: r.name,
      id: r.name + '/' + group.name,
      name: group.name === '未分类' ? r.name + '（其他）' : group.name
    }))
  )
})
const moving = computed(() => displayed.value.filter(r => Math.abs(r.pct) > 0))
const flat = computed(() => displayed.value.filter(r => r.pct === 0))
const total = computed(() => rows.value.reduce((v, r) => v + r.cap, 0))
const count = computed(() => displayed.value.reduce((v, r) => v + r.count, 0))
const ranked = computed(() => [...rows.value].sort((a, b) => b.pct - a.pct))
const chosen = ref('')
watch([market, expanded], () => {
  sector.value = ''
})
watch([market, expanded, sector], () => {
  if (expanded.value && panel.value?.open) panel.value.scrollTop = 0
  chosen.value = ''
})
const selected = computed(() =>
  displayed.value.find(r => (r.id || r.name) === chosen.value) || moving.value[0] || displayed.value[0]
)
const movers = computed(() => selected.value?.movers || (selected.value?.stocks || [])
  .filter(s => s.name)
  .sort((a, b) => Math.abs(b.pct) - Math.abs(a.pct) || b.cap - a.cap)
  .slice(0, 5))
const choose = (event) => {
  chosen.value = event.data.id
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
const largeLabels = computed(() => expanded.value && moving.value.length < 30)
const option = computed(() => ({
  animation: false,
  tooltip: {
    confine: true,
    renderMode: 'richText',
    formatter: ({ data: d }) =>
      (d.parent ? d.parent + ' / ' : '') + d.name +
      '  ' +
      signed(d.pct) +
      '%\n市值占比 ' +
      ((100 * d.cap) / total.value).toFixed(2) +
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
        fontSize: largeLabels.value ? 15 : 12,
        lineHeight: largeLabels.value ? 22 : 18,
        align: 'center',
        position: 'inside',
        formatter: ({ data: d }) => d.name + '\n' + signed(d.pct) + '%'
      },
      itemStyle: { gapWidth: 2, borderWidth: 0, borderColor: dark.value ? '#131a26' : '#fff' },
      data: moving.value.map((r) => {
        const { fill, ink } = tone(r.pct)
        return {
          id: r.id || r.name,
          parent: r.parent,
          name: r.name,
          pct: r.pct,
          count: r.count,
          gainers: r.gainers,
          cap: r.cap,
          value: Math.abs(r.pct),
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
dialog.sector-map {
  width: 96vw;
  height: 95dvh;
  max-width: none;
  max-height: none;
  margin: auto;
  padding: 0;
  background: var(--bg-surface);
  color: var(--text-primary);
  overflow: auto;
  overscroll-behavior: contain;
  container-type: inline-size;
}
dialog[open] {
  display: flex;
  flex-direction: column;
}
dialog header,
dialog .leaders {
  position: sticky;
  z-index: 2;
  background: var(--bg-surface);
}
dialog header { top: 0; }
dialog .leaders {
  bottom: 0;
  padding-bottom: 10px;
  border-top: 1px solid var(--border-subtle);
}
dialog::backdrop {
  background: var(--bg-overlay);
}
select {
  max-width: 48%;
  border: 1px solid var(--border-default);
  border-radius: 6px;
  padding: 6px;
  background: var(--bg-surface);
  color: inherit;
  font-size: 12px;
}
.flat-list {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 8px 14px 0;
  font-size: 12px;
  color: var(--text-secondary);
}
.flat-list button {
  background: var(--bg-muted);
  color: inherit;
  border: none;
  border-radius: 4px;
  padding: 4px 6px;
  cursor: pointer;
}
dialog .plot {
  flex: 1;
  min-height: max(300px, calc(var(--tiles) * 5px));
}
dialog .map {
  height: 100%;
}
.actions {
  display: flex;
  gap: 6px;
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
@container (max-width:900px) {
  dialog .plot { min-height: max(360px, calc(var(--tiles) * 12px)); }
}
@container (max-width:520px) {
  dialog .plot { min-height: max(400px, calc(var(--tiles) * 22px)); }
  dialog .leaders {
    flex-wrap: nowrap;
    white-space: nowrap;
    overflow-x: auto;
  }
  .legend span {
    width: 100%;
    margin-bottom: 5px;
  }
  .map {
    height: 380px;
  }
}
</style>
