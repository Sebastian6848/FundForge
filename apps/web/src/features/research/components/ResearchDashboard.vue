<script setup>
import { computed, ref } from 'vue'
import { useResearchBoard } from '../useResearchBoard'
import GroupAnalysis from './GroupAnalysis.vue'
import RankingOverlap from './RankingOverlap.vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'

defineEmits(['view-fund'])
const tabs = [
  { value: 'fund-dashboard', label: '分类表现' },
  { value: 'overlap', label: '榜单交集' },
  { value: 'industry-performance', label: '指数主题' },
  { value: 'etf-tracking', label: 'ETF 成交' }
]
const active = ref(tabs[0].value)
const { board, loading, error, cachedAt, refresh } = useResearchBoard(
  () => active.value === 'overlap' ? null : [active.value]
)
const etf = computed(() => active.value === 'etf-tracking')
const hasTurnover = computed(() => board.value?.items?.some(row => row.turnover_rate != null))
const hasDiscount = computed(() => board.value?.items?.some(row => row.discount_rate != null))
const amount = n => n == null ? '—' : (n / 1e8).toFixed(2) + ' 亿'
const percent = n => n == null ? '—' : n.toFixed(2) + '%'

</script>

<template>
  <section class="ui-card research">
    <div class="toolbar">
      <SegmentedControl v-model="active" :items="tabs" size="sm" aria-label="投研看板标签" />
      <span v-if="board && cachedAt" class="stamp" role="status">
        {{ error ? '更新失败，显示缓存' : '获取于' }} {{ cachedAt }}
      </span>
      <button v-if="active !== 'overlap'" class="ui-btn" :disabled="loading" @click="refresh++">
        {{ loading ? '获取中…' : error ? '重试' : '刷新' }}
      </button>
    </div>
    <RankingOverlap v-if="active === 'overlap'" @view-fund="$emit('view-fund', $event)" />
    <p v-else-if="!board" role="status" class="status">{{ error || '正在获取' + tabs.find(tab => tab.value === active).label + '数据…' }}</p>
    <GroupAnalysis v-else-if="!etf" :board="board" :themes="active === 'industry-performance'"
      @view-fund="$emit('view-fund', $event)" @rankings="active = 'overlap'" />
    <div v-else class="study">
      <header>
        <div>
          <h3>ETF 成交额排行</h3>
          <p>{{ board.summary.source === 'akshare.sina' ? '新浪财经' : '东方财富' }} 返回 {{ board.summary.total }} 只，按成交额展示前 {{ board.items.length }} 只</p>
        </div>
        <div class="breadth">
          <span class="up">上涨 {{ board.summary.positive }}</span>
          <span>持平 {{ board.summary.flat }}</span>
          <span class="down">下跌 {{ board.summary.negative }}</span>
          <strong>样本成交 {{ amount(board.summary.total_amount) }}</strong>
        </div>
      </header>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>基金名称 / 代码</th><th>最新价</th><th>涨跌幅</th><th>成交额</th>
              <th v-if="hasTurnover">换手率</th>
              <th v-if="hasDiscount">折溢价率</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in board.items" :key="row.fund_code" @click="$emit('view-fund', row.fund_code)">
              <th><button>{{ row.fund_name }}</button><small>{{ row.fund_code }}</small></th>
              <td>{{ row.latest_price.toFixed(3) }}</td>
              <td :class="{ up: row.change_percent > 0, down: row.change_percent < 0 }">{{ percent(row.change_percent) }}</td>
              <td>{{ amount(row.amount) }}</td>
              <td v-if="hasTurnover">{{ percent(row.turnover_rate) }}</td>
              <td v-if="hasDiscount">{{ percent(row.discount_rate) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped src="./study.css"></style>
<style scoped>
.research { padding: 18px 20px; min-width: 0; }
.toolbar, .breadth { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }
.toolbar { justify-content: space-between; border-bottom: 1px solid var(--border-default); padding-bottom: 14px; margin-bottom: 18px; }
.stamp { margin-left: auto; color: var(--text-secondary); font-size: 12px; }
.status { text-align: center; padding: 56px 0; }
@media (max-width: 650px) {
  .research { padding: 12px; }
  .toolbar { gap: 8px; }
  .toolbar :deep(.ff-segmented) { max-width: 100%; overflow-x: auto; }
}
</style>
