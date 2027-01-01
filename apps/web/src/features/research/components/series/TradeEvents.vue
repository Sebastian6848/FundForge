<script setup>
import { computed, ref, watch } from 'vue'
import TableViewport from '../../../../shared/tables/TableViewport.vue'
import { sortRows } from '../../../../shared/tables/rows'
import { tradingDate } from '../../../../shared/dates'
import { eventTables } from './eventTables'

const props = defineProps({ group: String, events: Array })
const config = computed(() => eventTables[props.group])
const today = tradingDate()
const key = ref('date')
const desc = ref(true)
const viewport = ref()
const rows = computed(() => sortRows(props.events, key.value, desc.value))
watch(rows, () => {
  viewport.value?.reset()
})
const maximum = computed(() => Math.max(0, ...rows.value.map((r) => Math.abs(r.value ?? 0))) || 1)
function sort(k) {
  desc.value = key.value !== k || !desc.value
  key.value = k
}
const tone = (n) => (n > 0 ? 'rise' : n < 0 ? 'fall' : '')
const format = (n) => n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const money = (n) => (n == null ? '—' : Math.abs(n) >= 1e8 ? format(n / 1e8) + '亿' : format(n / 1e4) + '万')
const pct = (n) => (n == null ? '—' : (n > 0 ? '+' : '') + format(n) + '%')
function amountTone(r) {
  if (props.group === 'bill') return tone(r.value)
  if (props.group === 'changes') return r.extra === '增持' ? 'rise' : r.extra === '减持' ? 'fall' : 'amount'
  return 'amount'
}
const precise = (n) => n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
function display(n, type) {
  if (n == null) return '—'
  if (type === 'ratio') return n > 0 && n < 0.0001 ? '<0.0001%' : precise(n) + '%'
  if (type === 'quantity' || type === 'shares' || type === 'price') return precise(n)
  if (type === 'money' || type === 'amount') return money(n)
  if (type === 'volume') return precise(n / 1e4)
  if (type === 'signed') return pct(n)
  return n
}
function hint(n, type) {
  if (n == null) return ''
  if (['money', 'amount'].includes(type)) return format(n) + ' 元'
  if (type === 'volume') return n.toLocaleString() + ' 股'
  if (type === 'shares' || type === 'quantity') return Math.round(n * 1e4).toLocaleString() + ' 股'
  return ''
}
function heat(n) {
  return {
    backgroundColor:
      'color-mix(in srgb, currentColor ' + Math.min(23, 5 + Math.abs(n) * 1.6) + '%, transparent)',
  }
}
</script>
<template>
  <div class="trades">
    <TableViewport ref="viewport" :priority="config.priority">
      <table :aria-label="config.name">
        <thead>
          <tr>
            <th
              v-for="[k, title] in config.columns"
              :key="k"
              :data-field="k"
              :aria-sort="key === k ? (desc ? 'descending' : 'ascending') : 'none'"
              :class="{ text: k === 'detail' }"
            >
              <button @click="sort(k)">
                {{ title }} <span>{{ key === k ? (desc ? '↓' : '↑') : '↕' }}</span>
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in rows" :key="i">
            <td
              v-for="[k, , type] in config.columns"
              :key="k"
              :class="[
                k === 'detail' ? 'text' : '',
                type === 'heat' ? 'performance' : '',
                type === 'signed' ? tone(r[k]) : '',
              ]"
              :title="hint(r[k], type)"
            >
              <template v-if="k === 'date'">
                {{ r.date }}
                <small v-if="group === 'unlock' && r.date > today" class="plan">计划</small>
              </template>
              <div v-else-if="k === 'value'" :class="amountTone(r)">
                <span v-if="group === 'changes'" class="badge">{{ r.extra || '—' }}</span>
                <b>{{ display(r.value, type) }}</b>
                <div class="track">
                  <div :style="{ width: (100 * Math.abs(r.value ?? 0)) / maximum + '%' }"></div>
                </div>
              </div>
              <template v-else-if="type === 'period'">
                {{ r.start || '—' }}
                <small v-if="r.start !== r.end">至 {{ r.end || '—' }}</small>
              </template>
              <template v-else-if="type === 'seats'">
                <div
                  v-for="[side, name] in [
                    ['买', r.detail],
                    ['卖', r.extra],
                  ]"
                  :key="side"
                  class="seat"
                >
                  <span :class="side === '买' ? 'rise' : 'fall'">{{ side }}</span>{{ name || '—' }}
                </div>
              </template>
              <span v-else-if="type === 'heat'" :class="tone(r[k])" :style="r[k] != null ? heat(r[k]) : {}">{{
                pct(r[k])
              }}</span>
              <template v-else>{{ display(r[k], type) }}</template>
            </td>
          </tr>
        </tbody>
      </table>
    </TableViewport>
  </div>
</template>
<style scoped>
.trades { container-type: inline-size; }
</style>
<style scoped src="../../../../shared/tables/detail.css"></style>
