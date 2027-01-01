<script setup>
import { computed, ref, watch } from 'vue'
import TableViewport from './TableViewport.vue'
import { sortRows, maxima } from './rows'

const props = defineProps({
  title: { type: String, required: true },
  rows: Array,
  columns: Array,
  primary: String,
  priority: Array,
  group: String,
  sortKey: String,
  interactive: Boolean,
  current: String,
})
defineEmits(['select'])
const key = ref(props.sortKey ?? props.columns[0][0])
const desc = ref(true)
const box = ref()
watch(
  () => props.columns,
  (columns) => {
    if (key.value && !columns.some(([k]) => k === key.value)) {
      key.value = props.sortKey ?? columns[0]?.[0]
      desc.value = true
    }
  },
)
const visible = computed(() => sortRows(props.rows, key.value, desc.value))
const max = computed(() => maxima(visible.value, props.primary, props.group))
function width(row) {
  const n = row[props.primary],
    m = max.value.get(props.group ? row[props.group] : '')
  return m && Number.isFinite(n) ? (100 * Math.abs(n)) / m + '%' : '0%'
}
function sort(k) {
  desc.value = k !== key.value || !desc.value
  key.value = k
}
watch([key, desc], () => {
  box.value?.reset()
})
const decimal = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const signed = new Intl.NumberFormat('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: 'exceptZero',
})
function display(n, type) {
  if (n == null || n === '' || (typeof n === 'number' && !Number.isFinite(n))) return '—'
  if (typeof type === 'function') return type(n)
  if (type === 'delta') return (n > 0 ? '+' : '') + decimal.format(n)
  if (type === 'heat') return signed.format(n) + '%'
  if (type === 'ratio') return decimal.format(n) + '%'
  if (type === 'number') return decimal.format(n)
  if (type === 'nav') return Number(n).toFixed(4)
  return n
}
const colored = (t) => ['heat', 'delta'].includes(t)
const tone = (n) => (n > 0 ? 'rise' : n < 0 ? 'fall' : '')
function heat(n) {
  return Number.isFinite(n)
    ? {
        backgroundColor:
          'color-mix(in srgb, currentColor ' + Math.min(23, 5 + Math.abs(n) * 1.6) + '%, transparent)',
      }
    : {}
}
</script>
<template>
  <div class="detail-grid">
    <TableViewport ref="box" :priority="priority || [primary]">
      <table :aria-label="title">
        <thead>
          <tr>
            <th
              v-for="[k, label] in columns"
              :key="k"
              :data-field="k"
              :aria-sort="key === k ? (desc ? 'descending' : 'ascending') : 'none'"
            >
              <button type="button" @click="sort(k)">
                {{ label }} <span>{{ key === k ? (desc ? '↓' : '↑') : '↕' }}</span>
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, i) in visible"
            :key="i"
            :class="{ interactive, current: current && current === row.code }"
            @click="interactive && $emit('select', row)"
          >
            <td
              v-for="[k, , type] in columns"
              :key="k"
              :title="row[k] == null ? '' : String(row[k])"
              :class="{ performance: colored(type) }"
            >
              <component
                :is="interactive ? 'button' : 'div'"
                v-if="type === 'identity' || type === 'security'"
                class="identity-cell"
              >
                <b>{{ row.rank }}</b><span
                  ><strong>{{ row[k] || '—' }}</strong><small
                    >{{ row.code }} {{ current && current === row.code ? '· 当前基金' : '' }}</small
                  ></span
                >
              </component>
              <template v-else>
                <span
                  :class="[colored(type) ? tone(row[k]) : k === primary ? 'amount' : '']"
                  :style="colored(type) ? heat(row[k]) : undefined"
                  >{{ display(row[k], type) }}</span
                >
                <div v-if="k === primary" class="track" :class="colored(type) ? tone(row[k]) : 'amount'">
                  <div :style="{ width: width(row) }"></div>
                </div>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!visible.length" class="empty">暂无记录</div>
    </TableViewport>
  </div>
</template>
<style scoped src="./detail.css"></style>
<style scoped>
.detail-grid {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  max-height: 100%;
  color: var(--text-secondary);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  container-type: inline-size;
}
.amount {
  font-weight: 600;
}
.interactive {
  cursor: pointer;
}
.current td,
tr:focus-within td {
  background: var(--accent-soft);
}
.identity-cell {
  display: flex;
  gap: 8px;
  text-align: left;
  align-items: center;
  max-width: 190px;
  white-space: normal;
  line-height: 1.4;
}
.identity-cell b {
  color: var(--accent);
}
.identity-cell span {
  opacity: 1;
  min-width: 80px;
}
.identity-cell strong {
  font-weight: 600;
  overflow-wrap: anywhere;
}
.table-frame:not(.full) .identity-cell strong {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}
.identity-cell small {
  display: block;
  font-size: 11px;
  color: var(--text-secondary);
  font-weight: 400;
}
@container (max-width: 480px) {
  .identity-cell {
    max-width: 130px;
  }
}
</style>
