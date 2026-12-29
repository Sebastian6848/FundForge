<script setup>
import { computed, ref, nextTick } from 'vue'
import ExposureFlow from './ExposureFlow.vue'
import { keyOf, money, sourceName, stockRows } from './exposure'

const props = defineProps({ report: Object })
const filter = ref('')
const table = ref(false)
const onlyOverlap = ref(false)
const expanded = ref(false)
const panel = ref()
const viewport = ref()
const zoom = ref(100)
const funds = computed(() => props.report.positions.filter(p => p.kind === 'fund'))
const missing = computed(() => funds.value.filter(p => !p.reported))
const selected = computed(() => stockRows(props.report.exposure, filter.value))
const overlaps = computed(() => selected.value.filter(r => r.fundCount >= 2))
const rows = computed(() => onlyOverlap.value ? overlaps.value : selected.value)
const maxAmount = computed(() => rows.value.reduce((max, row) =>
  row.parts.reduce((peak, part) => Math.max(peak, part.value), max), 0))
const share = value => props.report.total ? (100 * value / props.report.total).toFixed(2) + '%' : '—'
const vendors = { eastmoney: '东方财富', ths: '同花顺', tencent: '腾讯', sina: '新浪' }
async function enlarge() {
  expanded.value = true
  zoom.value = 100
  await nextTick()
  panel.value.showModal()
}

async function resize(next) {
  const el = viewport.value
  if (!el) return
  const ratio = next / zoom.value
  const x = (el.scrollLeft + el.clientWidth / 2) / el.scrollWidth
  const y = el.scrollTop + el.clientHeight / 2
  zoom.value = next
  await nextTick()
  el.scrollTo(x * el.scrollWidth - el.clientWidth / 2, y * ratio - el.clientHeight / 2)
}
</script>

<template>
  <section class="exposure">
    <component :is="expanded ? 'dialog' : 'div'" v-if="report.exposure.length" ref="panel"
      class="panel" aria-label="资产穿透图" @close="expanded = false">
      <div class="toolbar">
        <h3>穿透股票 <b>{{ rows.length }}</b> 只 <small v-if="!onlyOverlap">基金重合股 {{ overlaps.length }} 只</small></h3>
        <label title="至少两只不同基金披露持有同一股票，直接持股不计入基金数量">
          <input v-model="onlyOverlap" type="checkbox" />只看重合股票
        </label>
        <select v-model="filter" aria-label="筛选持仓来源">
          <option value="">全部持仓</option>
          <option v-if="report.positions.some(p => p.kind === 'stock')" value="direct">直接持股</option>
          <option v-for="p in funds.filter(f => f.reported)" :key="p.code" :value="p.code">{{ p.name }}（{{ p.code }}）</option>
        </select>
        <template v-if="expanded">
          <div class="zoom">
            <button aria-label="缩小" :disabled="zoom <= 25 || !rows.length" @click="resize(zoom - 25)">−</button>
            <button aria-label="恢复原始大小" @click="resize(100)">{{ zoom }}%</button>
            <button aria-label="放大" :disabled="zoom >= 250 || !rows.length" @click="resize(zoom + 25)">＋</button>
          </div>
          <button @click="panel.close()">关闭</button>
        </template>
        <template v-else>
          <div class="tabs">
            <button :aria-pressed="!table" @click="table = false">穿透图</button>
            <button :aria-pressed="table" @click="table = true">明细表</button>
          </div>
          <button v-if="!table" :disabled="!rows.length" @click="enlarge">放大查看</button>
        </template>
      </div>
      <p v-if="!rows.length" role="status">当前范围暂无两只及以上基金共同持有的股票。可取消筛选或查看其他持仓。</p>
      <div v-else-if="!table" ref="viewport" :key="filter + onlyOverlap" class="viewport">
        <div :style="expanded ? { zoom: zoom / 100, minWidth: 'min(760px, ' + zoom + '%)' } : {}">
          <ExposureFlow :rows="rows" :max-amount="maxAmount" />
        </div>
      </div>
    </component>
    <p v-if="missing.length" role="status">以下基金暂无可用披露，未计入穿透金额。{{ missing.map(f => f.name).join('、') }}</p>
    <p v-if="!report.exposure.length">暂无可展示的底层股票。可添加 A 股或有持仓披露的基金后再查看。</p>
    <div v-else-if="table && rows.length" class="scroll">
      <table>
        <thead><tr><th>底层股票</th><th class="source">持仓来源</th><th>报告期</th><th>持仓权重</th><th>穿透金额（元）</th><th>合计敞口（元）</th><th>账本占比</th></tr></thead>
        <tbody v-for="r in rows" :key="r.code" :style="{ '--stock': r.color }">
          <tr v-for="(part, i) in r.parts" :key="keyOf(part)">
            <th v-if="!i" :rowspan="r.parts.length" scope="rowgroup">
              <div class="stock-label">{{ r.name }}<small>{{ r.code }} <strong v-if="r.fundCount >= 2">{{ r.fundCount }} 只基金重合</strong></small></div>
            </th>
            <td class="source">
              <span :class="part.kind">{{ part.kind === 'stock' ? '直持' : '基金' }}</span>
              {{ sourceName(part) }}<small v-if="part.kind === 'fund'">{{ part.code }}</small>
            </td>
            <td class="date">{{ part.date || '—' }}</td>
            <td>{{ part.ratio.toFixed(2) }}%</td>
            <td>{{ money(part.value) }}</td>
            <td v-if="!i" :rowspan="r.parts.length"><b>{{ money(r.value) }}</b></td>
            <td v-if="!i" :rowspan="r.parts.length">{{ share(r.value) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>重合指至少两只不同基金披露持有同一股票，直接持股不计入基金数量。仅穿透一层。基金穿透金额按基金市值乘以披露权重计算，直接持股计入全部市值。占比按账本总资产计算。</p>
    <details v-if="funds.length">
      <summary>基金披露来源与报告期</summary>
      <div class="scroll"><table>
        <thead><tr><th>基金</th><th>来源</th><th>报告期</th><th>已识别股票</th></tr></thead>
        <tbody><tr v-for="f in funds" :key="f.code"><th>{{ f.name }}<small>{{ f.code }}</small></th>
          <td>{{ vendors[f.report_source] || f.report_source || '—' }}</td><td>{{ f.report_date || '—' }}</td><td>{{ f.reported || 0 }} 只</td>
        </tr></tbody>
      </table></div>
    </details>
  </section>
</template>

<style scoped>
.exposure { container-type: inline-size; font-variant-numeric: tabular-nums; }
.toolbar, .zoom, .tabs { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.toolbar { margin: 18px 0 14px; }
h3 { margin-right: auto; font-size: 15px; }
h3 b, summary, strong { color: var(--accent); }
h3 small { display: inline; margin-left: 8px; }
button, select { font: inherit; background: var(--bg-surface); color: inherit; border: 1px solid var(--border-default); border-radius: 6px; padding: 6px 10px; }
button, select, summary { cursor: pointer; }
select { max-width: 45%; min-width: 114px; }
.tabs { gap: 0; border-radius: 8px; padding: 3px; background: var(--bg-muted); }
.tabs button { border: none; background: transparent; color: var(--text-secondary); }
.tabs [aria-pressed=true] { color: var(--accent); font-weight: 600; background: var(--bg-surface); box-shadow: var(--shadow-card); }
label { display: inline-flex; gap: 6px; align-items: center; cursor: pointer; }
input { accent-color: var(--accent); width: 15px; height: 15px; }
dialog { margin: auto; width: 97vw; max-width: none; height: 96dvh; max-height: none; background: var(--bg-surface); color: inherit; border: 1px solid var(--border-default); border-radius: 12px; padding: 14px; }
dialog[open] { display: flex; flex-direction: column; container-type: inline-size; }
dialog::backdrop { background: var(--bg-overlay); }
dialog .toolbar { margin-top: 0; }
dialog .viewport { flex: 1; overflow: auto; overscroll-behavior: contain; }
.zoom { gap: 4px; }
.zoom button:nth-child(2) { min-width: 64px; }
@container (min-width: 571px) { select { max-width: 230px; } }
button:disabled { opacity: .4; cursor: default; }
.scroll { overflow: auto; border: 1px solid var(--border-default); border-radius: 8px; }
table { width: 100%; border-collapse: separate; border-spacing: 0; white-space: nowrap; text-align: right; }
td, th { padding: 12px 10px; }
th:first-child, .source { text-align: left; }
thead th { color: var(--text-secondary); font-size: 12px; background: var(--bg-subtle); }
th:first-child { position: sticky; left: 0; max-width: 36vw; white-space: normal; overflow-wrap: anywhere; min-width: 100px; }
tbody th { background: var(--bg-surface); }
tbody tr:first-child > * { border-top: 1px solid var(--border-default); }
tbody tr + tr > * { border-top: 1px dashed var(--border-subtle); }
tbody:hover td, tbody:hover th { background: var(--bg-subtle); }
.stock-label { padding-left: 9px; border-left: 4px solid var(--stock); }
small, p, .date { color: var(--text-secondary); font-size: 12px; font-weight: 400; }
small { display: block; margin-top: 4px; }
.source { max-width: 240px; min-width: 160px; white-space: normal; }
.source small { margin-left: 40px; }
.source span { font-size: 11px; margin-right: 4px; border-radius: 4px; padding: 3px 6px; color: var(--accent); background: var(--accent-soft); }
.source span.stock { color: var(--text-primary); background: color-mix(in srgb, #9166e5 19%, transparent); }
p { line-height: 1.7; margin: 12px 0; }
summary { margin-bottom: 10px; font-size: 12px; }
@container (max-width: 570px) {
  h3 { width: 100%; }
  .toolbar { justify-content: space-between; gap: 8px; }
  td, th { padding: 10px 6px; }
}
</style>
