<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ profiles: Array })
const expanded = ref(false)
const sharedOnly = ref(false)
const industries = computed(() => {
  const names = new Set(props.profiles.flatMap(f => Object.keys(f.industries)))
  return Array.from(names, name => ({
    name, max: Math.max(...props.profiles.map(f => f.industries[name] || 0))
  })).sort((a, b) => b.max - a.max)
})
const stocks = computed(() => {
  const byCode = new Map()
  for (const f of props.profiles) {
    for (const stock of f.stocks) {
      if (!byCode.has(stock.code)) byCode.set(stock.code, { ...stock, weights: {}, count: 0 })
      const item = byCode.get(stock.code)
      item.weights[f.code] = stock.weight
      item.count++
      item.weight = Math.max(item.weight, stock.weight)
    }
  }
  return [...byCode.values()].sort((a, b) => b.count - a.count || b.weight - a.weight)
})
const visible = computed(() => stocks.value.filter(s => !sharedOnly.value || s.count >= 2))
const maxWeight = computed(() => Math.max(.01, ...stocks.value.map(s => s.weight)))
const pct = n => n == null ? '—' : n.toFixed(2) + '%'
</script>

<template>
  <p class="dates"><span v-for="f in profiles" :key="f.code" class="fund-label" :style="{ '--fund': f.color }">
    {{ f.name }}　{{ f.date || '暂无报告期' }}
  </span></p>
  <div class="split">
    <div>
      <h3>行业分布</h3>
      <p>按行业占净值比例着色，颜色越深占比越高。横线表示缺少披露。</p>
      <div v-if="industries.length" class="scroll">
        <div class="heat" :style="{ gridTemplateColumns: 'minmax(95px, 1.6fr) repeat(' + profiles.length + ', minmax(70px, 1fr))' }">
          <span></span>
          <strong v-for="f in profiles" :key="f.code" :style="{ color: f.color }" :title="f.name">{{ f.code }}</strong>
          <template v-for="r in industries.slice(0, expanded ? undefined : 10)" :key="r.name">
            <span>{{ r.name }}</span>
            <b v-for="f in profiles" :key="f.code"
              :style="{ '--level': Math.sqrt((f.industries[r.name] || 0) / 100) * 60 + '%' }"
              :title="f.name + ' · ' + r.name">{{ pct(f.industries[r.name]) }}</b>
          </template>
        </div>
      </div>
      <p v-else>未披露行业权重</p>
      <button v-if="industries.length > 10" class="ui-btn" @click="expanded = !expanded">
        {{ expanded ? '收起' : '展开全部 ' + industries.length + ' 个行业' }}
      </button>
    </div>
    <div>
      <div class="line">
        <h3>前十大重仓股</h3>
        <label><input v-model="sharedOnly" type="checkbox" /> 仅看多只持有</label>
      </div>
      <p>按入选基金数排序。条长表示占各基金净值的比例，未列入前十不代表未持有。</p>
      <div class="stocks">
        <p v-if="!visible.length">{{ stocks.length ? '没有共同重仓股' : '暂无股票重仓披露' }}</p>
        <div v-for="s in visible" :key="s.code" class="stock">
          <div class="line"><strong>{{ s.name }}　{{ s.code }}</strong><small>{{ s.count }} 只基金</small></div>
          <template v-for="f in profiles" :key="f.code">
            <div v-if="s.weights[f.code] != null" class="weight" :style="{ '--fund': f.color }" :title="f.name">
              <span>{{ f.code }}</span>
              <span class="bar"><i :style="{width: s.weights[f.code] / maxWeight * 100 + '%'}"></i></span>
              <b>{{ pct(s.weights[f.code]) }}</b>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dates { display: flex; flex-wrap: wrap; gap: 12px 24px; padding-bottom: 14px; border-bottom: 1px solid var(--border-default); }
.scroll { overflow: auto; margin-bottom: 10px; }
.heat { display: grid; gap: 3px; font-size: 12px; text-align: center; }
.heat span { text-align: left; padding: 9px 6px 9px 0; position: sticky; left: 0; background: var(--bg-surface); }
.heat b { display: grid; place-items: center; border-radius: 4px; font-weight: 600; background: color-mix(in srgb, var(--accent) var(--level), var(--bg-subtle)); }
.heat strong { align-self: center; }
.stocks { max-height: 510px; overflow: auto; padding-right: 10px; }
.stock { border-top: 1px solid var(--border-default); padding: 12px 0; }
.weight { display: grid; align-items: center; grid-template-columns: 54px 1fr 60px; font-size: 12px; margin-top: 5px; }
.weight b { text-align: right; }
small, .weight span { color: var(--text-secondary); }
</style>
