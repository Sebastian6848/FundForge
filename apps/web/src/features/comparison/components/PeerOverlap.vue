<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ profiles: Array, pairs: Array })
const ranked = computed(() => [...props.pairs].sort((a,b) => (b.weight ?? -1) - (a.weight ?? -1)))
const selected = ref(0)
const pair = computed(() => ranked.value[selected.value])
const funds = computed(() => pair.value.codes.map(code => props.profiles.find(f => f.code === code)))
const peak = computed(() => Math.max(.01, ...pair.value.shared.flatMap(s => [s.left, s.right])))
const pct = n => n == null ? '—' : n.toFixed(2) + '%'
</script>

<template>
  <div class="split overlap">
    <div>
      <h3>重仓股加权重合度</h3>
      <p>限同一期披露的前十大股票。对每只共同股票取两边较小的净值占比，再相加。结果仅覆盖披露部分。</p>
      <button v-for="(r, i) in ranked" :key="r.codes.join()" :aria-pressed="selected === i" @click="selected = i">
        <span class="line"><strong>{{ r.codes.join(' × ') }}</strong><b>{{ pct(r.weight) }}</b></span>
        <span class="bar"><i :style="{ width: (r.weight || 0) + '%' }"></i></span>
        <small>{{ r.reason || (r.date + '　共同重仓 ' + r.shared.length + ' 只') }}</small>
      </button>
    </div>
    <div>
      <h3>共同持股权重</h3>
      <p>按对重合度的贡献排序。左右条形采用相同刻度，条形越长，仓位越高。</p>
      <div class="names">
        <strong v-for="f in funds" :key="f.code" class="fund-label" :style="{ '--fund': f.color }">
          {{ f.name }}<small>{{ f.code }}　{{ f.date }}</small>
        </strong>
      </div>
      <p v-if="!pair.shared.length">{{ pair.reason || '两只基金披露的前十大股票没有交集' }}</p>
      <div v-for="s in pair.shared" :key="s.code" class="mirror">
        <div><b>{{ pct(s.left) }}</b><span class="bar"><i :style="{ '--fund': funds[0].color, width: s.left / peak * 100 + '%' }"></i></span></div>
        <strong>{{ s.name }}<small>{{ s.code }}</small></strong>
        <div><span class="bar"><i :style="{ '--fund': funds[1].color, width: s.right / peak * 100 + '%' }"></i></span><b>{{ pct(s.right) }}</b></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.peer-detail .overlap { grid-template-columns: minmax(245px, 1fr) minmax(0, 2fr); }
button { --fund: var(--accent); display: block; width: 100%; background: var(--bg-surface); padding: 12px; text-align: left; border: 1px solid var(--border-default); border-radius: 8px; margin-bottom: 8px; }
button[aria-pressed=true], button:hover { border-color: var(--accent); background: var(--accent-soft); }
button b { font-size: 18px; }
button .bar { margin: 8px 0; }
small { display: block; color: var(--text-secondary); font-size: 12px; font-weight: 400; margin-top: 4px; }
.names { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 20px 0; }
.mirror { display: grid; grid-template-columns: 1fr 100px 1fr; align-items: center; text-align: center; border-top: 1px solid var(--border-default); padding: 13px 0; }
.mirror > div { display: flex; align-items: center; gap: 8px; }
.mirror .bar { flex: 1; height: 13px; }
.mirror b { width: 54px; }
.mirror div:first-child i { margin-left: auto; }
@media(max-width: 900px) { .peer-detail .overlap { grid-template-columns: minmax(0, 1fr); } }
@media(max-width: 560px) {
  .mirror { grid-template-columns: 1fr 82px 1fr; }
  .mirror > div { display: grid; }
  .mirror b { width: auto; }
  .mirror .bar { grid-row: 2; }
}
</style>
