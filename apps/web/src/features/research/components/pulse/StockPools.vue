<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({ pools: Object, industry: String })
const emit = defineEmits(['update:industry'])
const labels = { up: '涨停', broken: '炸板', down: '跌停' }
const active = ref('')
const query = ref('')
const sort = ref('signal')
const cash = n => n == null ? '—' : n >= 1e8 ? (n / 1e8).toFixed(1) + '亿' : Math.round(n / 1e4) + '万'
const pct = n => n == null ? '—' : (n > 0 ? '+' : '') + n.toFixed(2) + '%'
const signal = (row, key) => key === 'broken' ? row.opens : row.streak
const metric = (row, key) => sort.value === 'signal' ? signal(row, key) : row[sort.value]
const groups = computed(() => Object.keys(labels).filter(key => !active.value || active.value === key).map(key => {
  const rows = props.pools[key]?.filter(r => (!props.industry || r.industry === props.industry)
    && [r.name, r.code, r.industry].some(v => v?.includes(query.value)))
  rows?.sort((a, b) => (metric(b, key) ?? -1) - (metric(a, key) ?? -1) || b.amount - a.amount)
  return { key, rows, max: Math.max(1, ...rows?.map(r => metric(r, key) || 0) || []) }
}))
watch(() => props.industry, () => { active.value = ''; query.value = '' })
function badge(row, key) {
  if (sort.value === 'amount') return cash(row.amount)
  if (sort.value === 'turnover') return row.turnover == null ? '—' : row.turnover.toFixed(1) + '%'
  if (key === 'broken') return row.opens == null ? '—' : '开板 ' + row.opens + ' 次'
  return row.streak ? row.streak === 1 ? (key === 'up' ? '首板' : '首日') : row.streak + ' 连板' : '—'
}
function detail(row, key) {
  return [row.name + ' ' + row.code, row.industry + ' ' + pct(row.pct),
    (key === 'broken' ? '首次触板 ' : '最后封板 ') + (row.limit_time || '—'),
    '成交额 ' + cash(row.amount), '换手率 ' + pct(row.turnover).replace('+', ''),
    '开板 ' + (row.opens ?? '—') + ' 次', key === 'broken' ? '' : '封单额 ' + cash(row.sealed_amount)].join('\n')
}
</script>

<template>
  <section class="ui-card pools">
    <header>
      <h3>涨跌停股池</h3>
      <button v-if="industry" class="filter" @click="emit('update:industry', '')">{{ industry }} ×</button>
      <input v-model.trim="query" type="search" aria-label="筛选股池" placeholder="名称 / 代码 / 行业" />
      <select v-model="sort" aria-label="股池排序">
        <option value="signal">连板 / 开板</option><option value="amount">成交额</option><option value="turnover">换手率</option>
      </select>
    </header>
    <nav>
      <button v-for="(label, key) in labels" :key="key" :class="key" :aria-pressed="active === key"
        @click="active = active === key ? '' : key">
        {{ label }} <b>{{ pools[key]?.length ?? '—' }}</b><small>家</small>
        <span>{{ key === 'broken' ? '开板' : '最高' }}
          {{ pools[key]?.length ? Math.max(...pools[key].map(r => signal(r, key) ?? 0)) || '—' : '—' }}{{ key === 'broken' ? '次' : '板' }}</span>
      </button>
    </nav>
    <div class="blocks" :class="{ combined: !active }">
      <section v-for="{ key, rows, max } in groups" :key="key" :class="key">
        <h4 v-if="active || query || industry">{{ labels[key] }} <small>{{ rows?.length ?? '—' }} 家</small>
          <button v-if="active" class="filter" @click="active = ''">显示全部</button>
        </h4>
        <small v-if="!rows">股池暂不可用</small>
        <small v-else-if="!rows.length">{{ query || industry ? '没有匹配的股票' : '暂无股票' }}</small>
        <div v-else class="tiles" :key="sort + query + industry">
          <RouterLink v-for="row in rows" :key="row.code" :to="'/stock/' + row.code" :title="detail(row, key)"
            :style="{ '--level': 10 + 76 * (metric(row, key) || 0) / max + '%' }"
            :class="{ intense: metric(row, key) / max > 0.6 }">
            <strong>{{ row.name }}</strong>
            <span>{{ pct(row.pct) }}</span>
            <small>{{ badge(row, key) }}</small>
          </RouterLink>
        </div>
      </section>
    </div>
    <small>点击上方股池切换范围 · 同池颜色越深，所选指标越高 · 悬停查看个股明细</small>
  </section>
</template>

<style scoped>
.pools { display: flex; flex-direction: column; gap: 12px; padding: 16px; }
header, h4 { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
h3 { margin: 0; font-size: 15px; }
input, select, .filter { font-size: 12px; padding: 6px 8px; border: 1px solid var(--border-default); border-radius: 6px; background: var(--bg-subtle); color: inherit; }
input { margin-left: auto; width: 153px; }
.filter { color: var(--accent); cursor: pointer; }
small { font-size: 11px; color: var(--text-secondary); }
.up { --tone: var(--up); --fill: #d92e3e; }
.down { --tone: var(--down); --fill: #008565; }
.broken { --tone: #d78b17; --fill: #c4770b; }
nav { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 8px; }
nav button { display: flex; align-items: center; gap: 5px; color: var(--tone); cursor: pointer; font-weight: 650; font-size: 13px; padding: 7px 10px; border-radius: 6px; background: color-mix(in srgb, var(--tone) 7%, transparent); border: 1px solid transparent; }
nav b { font-size: 22px; }
nav button[aria-pressed=true], nav button:hover { border-color: var(--tone); }
nav span { font-weight: 400; margin-left: auto; color: var(--text-secondary); font-size: 11px; }
.blocks { height: 400px; overflow-y: auto; scrollbar-width: thin; padding-right: 3px; }
h4 { margin: 0 0 7px; font-size: 13px; color: var(--tone); }
.combined { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 8px; }
.blocks section { min-width: 0; overflow-y: auto; scrollbar-width: thin; }
.combined section { max-height: 400px; }
.combined .tiles { grid-template-columns: repeat(auto-fill, minmax(min(76px, 100%),1fr)); }
.combined a { min-width: 0; }
.combined .tiles strong { min-width: 0; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(83px,1fr)); gap: 3px; }
a { background: color-mix(in srgb, var(--fill) var(--level), var(--bg-surface)); color: var(--text-primary); border-radius: 4px; display: grid; text-align: center; padding: 7px 1px; font-size: 12px; text-decoration: none; line-height: 1.5; }
a:hover { outline: 2px solid var(--tone); }
a strong { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
a small { color: inherit; opacity: .85; }
a.intense { color: white; }
@container (max-width: 960px) { nav span { display: none; } }
@media (max-width: 650px) {
  .pools { padding: 12px; }
  nav { gap: 4px; }
  nav button { padding: 6px; gap: 3px; justify-content: center; }
  nav span, nav small { display: none; }
  nav b { font-size: 17px; }
  .tiles { grid-template-columns: repeat(auto-fill, minmax(72px,1fr)); }
  .combined { gap: 4px; }
}
</style>
