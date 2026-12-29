<script setup>
import { computed, ref, watch } from 'vue'
import { useResearchBoard } from '../useResearchBoard'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'

const emit = defineEmits(['view-fund'])
const categories = { gp: '股票型', hh: '混合型', zs: '指数型', zq: '债券型', qdii: 'QDII', fof: 'FOF' }
const periods = { '1m': '近1月', '3m': '近3月', '6m': '近半年' }
const category = defineModel('category')
const props = defineProps({ revision: Number })
const period = ref('1m')
const { board, loading, error, cachedAt, refresh } = useResearchBoard(
  () => ['overlap', category.value, period.value]
)
watch(() => props.revision, () => refresh.value++)
const mode = ref('both')
const lists = computed(() => {
  const groups = { both: [], short: [], annual: [] }
  for (const item of board.value?.items || []) {
    const key = !item.short_rank ? 'annual' : !item.annual_rank ? 'short' : 'both'
    groups[key].push(item)
  }
  return groups
})
const filters = computed(() => [
  { value: 'both', label: '两期入榜 ' + lists.value.both.length },
  { value: 'short', label: '仅' + periods[period.value] + ' ' + lists.value.short.length },
  { value: 'annual', label: '仅近1年 ' + lists.value.annual.length }
])
watch([category, period], () => { mode.value = 'both' })
const percent = value => value == null ? '—' : value.toFixed(2) + '%'
const tone = value => value > 0 ? 'up' : value < 0 ? 'down' : ''
</script>

<template>
  <div class="study ui-card panel">
    <header>
      <div>
        <h3>榜单交集 · {{ categories[category] }}前 100</h3>
        <p>按份额代码匹配两期榜单，未入榜不代表亏损。</p>
      </div>
      <div class="controls">
        <select v-model="category" class="ui-btn" aria-label="基金类型">
          <option v-for="(label, key) in categories" :key="key" :value="key">{{ label }}</option>
        </select>
        <select v-model="period" class="ui-btn" aria-label="短期榜单">
          <option v-for="(label, key) in periods" :key="key" :value="key">{{ label }}</option>
        </select>
        <button class="ui-btn" :disabled="loading" @click="refresh++">{{ loading ? '获取中…' : error ? '重试' : '刷新榜单' }}</button>
      </div>
    </header>
    <p v-if="!board" role="status">{{ error || '正在获取两期榜单…' }}</p>
    <template v-else>
      <header>
        <SegmentedControl v-model="mode" :items="filters" size="sm" aria-label="入榜范围" />
        <span role="status">{{ error ? '更新失败，显示缓存' : '获取于' }} {{ cachedAt }} · {{ board.source === 'ths' ? '同花顺' : '东方财富' }} · 不同份额分别列示</span>
      </header>
      <div v-if="lists[mode].length" class="scroll">
        <table>
          <thead>
            <tr>
              <th>基金名称 / 代码</th><th>{{ periods[period] }}排名</th><th>近1年排名</th>
              <th>{{ periods[period] }}收益</th><th>近1年收益</th><th>净值日期</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in lists[mode]" :key="row.code" @click="emit('view-fund', row.code)">
              <th><button :title="row.name">{{ row.name }}</button><small>{{ row.code }}</small></th>
              <td>{{ row.short_rank || '—' }}</td><td>{{ row.annual_rank || '—' }}</td>
              <td :class="tone(row.short_return)">{{ percent(row.short_return) }}</td>
              <td :class="tone(row.annual_return)">{{ percent(row.annual_return) }}</td>
              <td>
                {{ row.short_date || row.annual_date || '—' }}
                <small v-if="row.short_date && row.annual_date && row.short_date !== row.annual_date">年榜 {{ row.annual_date }}</small>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else>该范围内没有基金，请切换入榜范围或周期。</p>
    </template>
  </div>
</template>

<style scoped src="./study.css"></style>
<style scoped>
.controls { display: flex; gap: 8px; flex-wrap: wrap; }
.scroll { max-height: 60vh; }
thead th { position: sticky; top: 0; z-index: 1; }
thead th:first-child { z-index: 2; }
</style>
