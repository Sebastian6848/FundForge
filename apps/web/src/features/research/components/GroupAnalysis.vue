<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ board: Object, themes: Boolean })
const emit = defineEmits(['view-fund'])
const category = defineModel('category')
const periods = { '1m': '近1月', '3m': '近3月', '6m': '近半年', '1y': '近1年', '3y': '近3年' }
const period = ref('1m')
const theme = ref('')
const groups = computed(() => props.board.cards)
const current = computed(() => groups.value.find(card => card.key === (props.themes ? theme.value : category.value)) || (props.themes ? groups.value[0] : null))
const percent = value => value == null ? '—' : value.toFixed(2) + '%'
const tone = value => value > 0 ? 'up' : value < 0 ? 'down' : ''
function heat(value) {
  if (!value) return {}
  return { background: 'color-mix(in srgb, currentColor ' + Math.min(30, 6 + Math.abs(value) * .8) + '%, transparent)' }
}
function choose(key) {
  if (props.themes) theme.value = key
  else category.value = key
}
const periodMax = computed(() => Math.max(1, ...current.value.items.map(r => Math.abs(r['return_' + period.value] || 0))))
</script>

<template>
  <div class="study split">
    <section class="ui-card panel">
      <header>
        <div>
          <h3>{{ themes ? '指数主题' : '分类表现' }} · 收益中位数</h3>
          <p>{{ themes ? '指数型年榜前 ' + board.sample_size + ' 条按名称归类' : '各类年榜前 100 份' }} · 选择分组查看明细</p>
        </div>
      </header>
      <p v-if="board.missing?.length">缺少{{ board.missing.join('、') }}数据</p>
      <div class="scroll">
        <table>
          <thead><tr>
            <th>分组</th><th>份额</th><th v-for="label in periods" :key="label">{{ label }}</th>
            <th title="近一月正收益份额占比">月正收益比</th>
          </tr></thead>
          <tbody>
            <tr v-for="{ key, name, source, summary: stats } in groups" :key="key" :class="{ selected: key === current?.key }" @click="choose(key)">
              <th><button :aria-pressed="key === current?.key" :title="source === 'ths' ? '同花顺' : '东方财富'">{{ name }}</button></th>
              <td>{{ stats.total }}</td>
              <td v-for="(label, k) in periods" :key="k" :class="tone(stats['return_' + k + '_median'])"
                :style="heat(stats['return_' + k + '_median'])" :title="label + '有效样本 ' + stats['return_' + k + '_count'] + ' 份'">
                {{ percent(stats['return_' + k + '_median']) }}
              </td>
              <td>{{ percent(stats.positive_1m_rate) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section v-if="current" class="ui-card panel">
      <header>
        <div><h3>{{ current.name }} · 年榜明细</h3>
          <p>{{ current.source === 'ths' ? '同花顺' : '东方财富' }} · {{ current.items.length }} / {{ current.summary.total }} 份</p>
        </div>
        <select v-model="period" class="ui-btn" aria-label="明细收益周期"><option v-for="(name, k) in periods" :key="k" :value="k">{{ name }}</option></select>
      </header>
      <div class="scroll">
        <table>
          <thead><tr><th>基金 / 名次</th><th>净值日期</th><th>{{ periods[period] }}收益</th></tr></thead>
          <tbody>
            <tr v-for="fund in current.items" :key="fund.fund_code" @click="emit('view-fund', fund.fund_code)">
              <th><button :title="fund.fund_name">{{ fund.fund_name || fund.fund_code }}</button><small>{{ fund.fund_code }} · 第 {{ fund.rank }} 名</small></th>
              <td>{{ fund.nav_date?.slice(5) || '—' }}</td>
              <td :class="tone(fund['return_' + period])">
                {{ percent(fund['return_' + period]) }}
                <i :style="{ width: Math.abs(fund['return_' + period] || 0) / periodMax * 100 + '%' }"></i>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section v-else class="ui-card panel">当前分类暂不可用，请切换分组或刷新。</section>
  </div>
</template>

<style scoped src="./study.css"></style>
<style scoped>
.split { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(345px, 1fr); gap: 14px; }
.scroll { max-height: 279px; scrollbar-width: thin; }
header { min-height: 46px; margin-bottom: 10px; }
th, td { padding: 10px 6px; font-size: 12px; }
.panel:last-child th, .panel:last-child td { padding-block: 6px; }
.panel:last-child button { max-width: min(16vw, 195px); }
i { display: block; height: 3px; margin: 4px 0 0 auto; border-radius: 2px; background: currentColor; }
.selected th { box-shadow: inset 3px 0 var(--accent); color: var(--accent); background: var(--bg-active); }
@container (max-width: 970px) { .split { grid-template-columns: minmax(0,1fr); } .panel:last-child button { max-width: 40vw; } }
</style>
