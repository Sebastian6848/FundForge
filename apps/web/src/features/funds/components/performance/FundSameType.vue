<script setup>
import DetailTable from '../../../../shared/tables/DetailTable.vue'
import { computed, ref, shallowRef, watch } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import { fundAPI } from '../../api'

const props = defineProps({
  info: { type: Object, required: true },
  expandable: Boolean,
  isExpanded: Boolean
})
defineEmits(['fund-select', 'expand'])
const period = defineModel('period', { type: String, default: '1m' })
const periods = { '1m': '近一月', '3m': '近三月', '6m': '近半年', '1y': '近一年', '2y': '近两年', '3y': '近三年', ytd: '今年来' }
const categories = [
  [/QDII|海外型/i, 'qdii', 'QDII'],
  [/FOF|基金中基金/i, 'fof', 'FOF'],
  [/指数|ETF/i, 'zs', '指数型'],
  [/混合/, 'hh', '混合型'],
  [/债券|纯债/, 'zq', '债券型'],
  [/股票/, 'gp', '股票型']
]
const group = computed(() => {
  const { fund_type, fund_name, is_hb } = props.info
  if ([true, 1, '1', 'true'].includes(is_hb) || /货币/.test(fund_type)) return null
  const label = fund_type || ''
  return categories.find(([pattern]) => pattern.test(label || fund_name))
})
const board = shallowRef(null)
const loading = ref(false)
const retry = ref(0)
watch([group, period, retry], async ([category, range], _, cleanup) => {
  board.value = null
  loading.value = Boolean(category)
  if (!category) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  const { signal } = controller
  try {
    const { data } = await fundAPI.getRankings({ category: category[1], period: range, page_size: 20 }, signal)
    if (!signal.aborted && data.success) board.value = data
  } catch {
    if (!signal.aborted) board.value = null
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

const metrics = computed(() => {
  const columns = { daily_return: '日涨幅', return1w: '近一周', ...Object.fromEntries(
    Object.entries(periods).map(([key, label]) => [key === 'ytd' ? key : 'return' + key, label])
  ) }
  const sort = period.value === 'ytd' ? 'ytd' : 'return' + period.value
  return [sort, ...Object.keys(columns).filter(key => key !== sort)].map(key => [key, columns[key]])
})
const tableColumns = computed(() => {
  const returns = [...metrics.value, ['sinceInception', '成立以来']].map(([key, label]) => [key,label,'heat'])
  return [['name','排名 / 基金','identity'], returns[0], ['nav','单位净值','nav'], ['navDate','净值日'],
    ['cumulative_nav','累计净值','nav'], ...returns.slice(1)]
})
</script>

<template>
  <UiCard title="同类型基金涨幅榜" :meta="group?.[2]" :expandable="expandable"
    :expanded="isExpanded" @expand="$emit('expand')">
    <template #actions>
      <select v-if="group" v-model="period" aria-label="同类涨幅排序周期" class="ui-btn">
        <option v-for="(label, key) in periods" :key="key" :value="key">{{ label }}</option>
      </select>
    </template>
    <div v-if="!group" class="status">该基金类型暂无可比的收益排行</div>
    <div v-else-if="loading" class="status">正在加载同类排行…</div>
    <div v-else-if="!board?.data?.length" class="status">
      暂无排行数据 <button class="ui-btn" @click="retry++">重试</button>
    </div>
    <template v-else>
      <DetailTable title="同类涨幅榜" :rows="board.data" :columns="tableColumns"
        :primary="metrics[0][0]" :priority="[metrics[0][0], 'nav', 'daily_return', 'return1y']" :sort-key="metrics[0][0]" :current="info.fund_code"
        interactive @select="$emit('fund-select', $event.code)" />
    </template>
  </UiCard>
</template>

<style scoped>
.status { color: var(--text-secondary); font-size: 12px; margin: 0 0 12px; }
</style>
