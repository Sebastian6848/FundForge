<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ events: Array, missing: Array })
const active = ref('')
const query = ref('')
const types = computed(() => {
  const counts = new Map()
  for (const row of props.events || []) {
    if (!counts.has(row.event)) counts.set(row.event, new Set())
    counts.get(row.event).add(row.code)
  }
  return Object.fromEntries([...counts].map(([type, stocks]) => [type, stocks.size]))
})
const rows = computed(() => props.events?.filter(r => (!active.value || r.event === active.value)
  && (r.name + r.code + r.event).includes(query.value)))
const tone = event => ['大笔买入', '火箭发射'].includes(event) ? 'var(--up)' : 'var(--down)'
</script>

<template>
  <section class="ui-card flow">
    <header><h3>盘口异动</h3><input v-model.trim="query" type="search" placeholder="股票 / 类型" aria-label="筛选异动" /></header>
    <small v-if="!events">异动数据暂不可用</small>
    <template v-else>
      <div class="counts">
        <button v-for="(count, type) in types" :key="type" :style="{ '--tone': tone(type) }"
          :aria-pressed="active === type" @click="active = active === type ? '' : type">
          {{ type }} <b>{{ count }} 只</b>
          <i :style="{ width: count + '%' }"></i>
        </button>
      </div>
      <div class="tape">
        <RouterLink v-for="(row, i) in rows" :key="i" :to="'/stock/' + row.code" :style="{ '--tone': tone(row.event) }">
          <time>{{ row.time || '—' }}</time><strong>{{ row.name }}</strong><small>{{ row.code }}</small><b>{{ row.event }}</b>
        </RouterLink>
        <small v-if="!rows.length">暂无匹配异动</small>
      </div>
      <small v-if="missing?.length">{{ missing.join('、') }} 暂不可用</small>
      <small>按各类最近 100 条内的股票去重 · 时刻可能来自前一交易日</small>
    </template>
  </section>
</template>

<style scoped>
.flow { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
header, .counts button { display: flex; align-items: center; justify-content: space-between; }
h3 { font-size: 15px; margin: 0; }
input { font-size: 12px; width: 125px; color: inherit; background: var(--bg-subtle); border: 1px solid var(--border-default); padding: 6px 8px; border-radius: 6px; }
small, time { color: var(--text-secondary); font-size: 11px; }
.counts { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.counts button { background: var(--bg-subtle); position: relative; padding: 6px 9px; border: 1px solid transparent; color: inherit; cursor: pointer; border-radius: 5px; font-size: 12px; overflow: hidden; }
.counts button[aria-pressed=true] { border-color: var(--tone); }
.counts b { font-size: 15px; }
i { position: absolute; inset: auto auto 0 0; height: 3px; background: var(--tone); }
.tape { flex: 1 1 320px; overflow: auto; scrollbar-width: thin; max-height: 450px; }
a { display: grid; grid-template-columns: 59px 1fr 50px 62px; align-items: center; gap: 3px; border-bottom: 1px solid var(--border-subtle); font-size: 12px; text-decoration: none; color: inherit; padding: 8px 0; }
a:hover { background: var(--bg-hover); }
b { color: var(--tone); }
a b { text-align: center; padding: 3px 0; border-radius: 4px; background: color-mix(in srgb, var(--tone) 9%, transparent); }
</style>
