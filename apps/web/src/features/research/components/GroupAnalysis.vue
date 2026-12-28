<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ board: Object, themes: Boolean })
const emit = defineEmits(['view-fund', 'rankings'])
const periods = { '1m': '近1月', '3m': '近3月', '6m': '近半年', '1y': '近1年', '3y': '近3年' }
const selected = ref('')
const groups = computed(() => props.board.cards)
const current = computed(() => groups.value.find(card => card.key === selected.value) || groups.value[0])
const number = value => value == null ? '—' : value.toFixed(2)
const percent = value => value == null ? '—' : number(value) + '%'
const tone = value => value > 0 ? 'up' : value < 0 ? 'down' : ''
function heat(value) {
  if (!value) return {}
  const intensity = Math.min(18, 4 + Math.abs(value) / 2)
  return { background: `color-mix(in srgb, currentColor ${intensity}%, transparent)` }
}
</script>

<template>
  <div class="study">
    <header>
      <div>
        <h3>{{ themes ? '指数基金主题表现' : '各类基金年榜前 100 的收益中位数' }}</h3>
        <p v-if="themes">按名称归类指数型近一年榜前 {{ board.sample_size }} 条，未识别的份额不参与统计。各期展示收益中位数。</p>
        <p v-else>各类分别取近一年收益前 100 个份额。按各期有效样本统计，选择分组查看明细。</p>
        <p v-if="board.missing?.length">未获取到 {{ board.missing.join('、') }} 榜单，可刷新重试。</p>
      </div>
      <button class="ui-btn" @click="emit('rankings')">查看公开榜单交集 →</button>
    </header>
    <template v-if="current">
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>分组</th><th>份额数</th>
              <th v-for="label in periods" :key="label">{{ label }}</th>
              <th>近1月正收益占比</th><th>来源</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ key, name, source, summary: stats } in groups" :key="key"
              :class="{ selected: key === current.key }" @click="selected = key">
              <th><button :aria-pressed="key === current.key">{{ name }}</button></th>
              <td>{{ stats.total }}</td>
              <td v-for="(label, period) in periods" :key="period"
                :class="tone(stats['return_' + period + '_median'])"
                :style="heat(stats['return_' + period + '_median'])"
                :title="label + '有效样本 ' + stats['return_' + period + '_count'] + ' 份'">
                {{ percent(stats['return_' + period + '_median']) }}
              </td>
              <td>
                <span class="bar"><i :style="{ width: (stats.positive_1m_rate || 0) + '%' }"></i></span>
                {{ percent(stats.positive_1m_rate) }}
              </td>
              <td>{{ source === 'ths' ? '同花顺' : '东方财富' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <header>
        <div>
          <h3>{{ current.name }}基金明细</h3>
          <p>按{{ themes ? '指数型' : current.name }}近一年榜单名次排序，显示 {{ current.items.length }} / {{ current.summary.total }} 条。</p>
        </div>
      </header>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>基金名称 / 代码</th><th>年榜名次</th><th v-for="label in periods" :key="label">{{ label }}</th>
              <th>净值日期</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="fund in current.items" :key="fund.fund_code" @click="emit('view-fund', fund.fund_code)">
              <th><button :title="fund.fund_name">{{ fund.fund_name || fund.fund_code }}</button><small>{{ fund.fund_code }}</small></th>
              <td>{{ fund.rank }}</td>
              <td v-for="(_, period) in periods" :key="period" :class="tone(fund['return_' + period])">
                {{ percent(fund['return_' + period]) }}
              </td>
              <td>{{ fund.nav_date || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>不同份额分别列示，缺失值用「—」表示。样本仅覆盖榜单内基金。</p>
    </template>
  </div>
</template>

<style scoped src="./study.css"></style>
<style scoped>
.bar { display: inline-block; width: 48px; margin-right: 5px; height: 6px; vertical-align: middle; background: var(--bg-muted); border-radius: 4px; }
.bar i { display: block; height: 100%; background: var(--accent); border-radius: inherit; }
.selected th { box-shadow: inset 3px 0 var(--accent); color: var(--accent); background: var(--accent-soft); }
</style>
