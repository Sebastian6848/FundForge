<script setup>
import { computed, ref } from 'vue'
import { flowLayout, money, sourceName } from './exposure'

const props = defineProps({ rows: Array, maxAmount: Number })
const graph = computed(() => flowLayout(props.rows, props.maxAmount))
const focus = ref(null)
const matches = edge => !focus.value || focus.value === 's' + edge.key || focus.value === 't' + edge.stock.code
const byStock = computed(() => {
  const groups = new Map()
  for (const edge of graph.value.edges) {
    if (!matches(edge)) continue
    const code = edge.stock.code
    if (!groups.has(code)) groups.set(code, [])
    groups.get(code).push(edge)
  }
  return groups
})
const amount = edges => edges.length ? '¥' + money(edges.reduce((sum, edge) => sum + edge.part.value, 0)) : '—'
</script>

<template>
  <div class="flow" @mouseleave="focus = null" @focusout="!$event.currentTarget.contains($event.relatedTarget) && (focus = null)">
    <div class="heads"><span>持仓来源</span><span>底层股票</span></div>
    <div class="plot" :style="{ height: graph.height + 'px' }">
      <svg :viewBox="'0 0 1000 ' + graph.height" preserveAspectRatio="none" aria-label="持仓至底层股票的穿透金额">
        <path v-for="edge in graph.edges" :key="edge.key + '-' + edge.stock.code"
          :d="edge.path" :stroke="edge.stock.color" :stroke-width="edge.width"
          :opacity="matches(edge) ? (focus ? 0.95 : 0.68) : 0.08">
          <title>{{ sourceName(edge.part) }} → {{ edge.stock.name }}　¥{{ money(edge.part.value) }}　{{ edge.part.ratio }}%</title>
        </path>
      </svg>
      <button v-for="node in graph.left" :key="node.key" class="origin"
        :style="{ top: node.y + 'px' }" :title="node.label"
        :class="{ muted: !node.links.some(matches), active: focus === 's' + node.key }"
        @mouseenter="focus = 's' + node.key" @focus="focus = 's' + node.key" @click="focus = 's' + node.key">
        <span>{{ node.label }}</span>
        <small><em>{{ node.key === 'direct' ? '股票' : node.key }}</em>{{ amount(node.links.filter(matches)) }}</small>
      </button>
      <button v-for="node in graph.right" :key="node.code" class="target"
        :style="{ top: node.y + 'px', '--stock': node.color }" :title="node.name"
        :class="{ muted: !byStock.has(node.code), active: focus === 't' + node.code }"
        @mouseenter="focus = 't' + node.code" @focus="focus = 't' + node.code" @click="focus = 't' + node.code">
        <span>{{ node.name }} <em>{{ node.code }}</em></span>
        <b>{{ amount(byStock.get(node.code) || []) }}</b>
      </button>
    </div>
    <div class="hint">
      <span>线越粗，穿透金额越大。选择节点可查看关联持仓及金额。</span>
      <button v-if="focus" @click="focus = null">显示全部连线</button>
    </div>
  </div>
</template>

<style scoped>
.flow { --left: 26%; --right: 29%; padding: 16px 20px; border: 1px solid var(--border-default); border-radius: 10px; background: var(--bg-subtle); }
.heads, .hint, .target, small { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.heads, .hint, em { font-size: 12px; color: var(--text-secondary); font-weight: 400; font-style: normal; }
.plot { position: relative; margin: 5px 0; }
svg { position: absolute; left: var(--left); width: calc(100% - var(--left) - var(--right)); height: 100%; fill: none; }
button { font: inherit; color: inherit; border: 0; background: none; cursor: pointer; }
.plot button { position: absolute; transform: translateY(-50%); text-align: left; padding: 10px 12px; font-weight: 600; background: var(--bg-surface); border-radius: 6px; border: 1px solid var(--border-default); }
.plot .origin { left: 0; width: var(--left); border-right: 4px solid var(--accent); }
.plot .target { right: 0; width: var(--right); border-left: 4px solid var(--stock); min-height: 46px; }
span, small, b { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.plot span { display: block; }
small { margin-top: 6px; font-size: 12px; }
.target em { margin-left: 4px; }
b { flex-shrink: 0; font-weight: 600; }
.plot .active { outline: 2px solid var(--stock, var(--accent)); }
.muted { opacity: .42; }
.hint { min-height: 22px; flex-wrap: wrap; }
.hint span { white-space: normal; }
.hint button { color: var(--accent); }
@media (prefers-reduced-motion: no-preference) { path, .plot button { transition: opacity .15s; } }
@container (max-width: 840px) {
  .flow { --left: 30%; --right: 31%; padding: 10px 6px; }
  .plot button { display: block; padding: 6px; font-size: 12px; }
  small, b { display: block; margin-top: 3px; font-size: 11px; }
  em { display: none; }
}
</style>
