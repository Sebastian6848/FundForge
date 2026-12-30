<script setup>
import { computed, onUnmounted, ref, shallowRef } from 'vue'
import { fundAPI } from '../../funds/api'
import PeerOverlap from './PeerOverlap.vue'
import PeerCosts from './PeerCosts.vue'
import PeerPositions from './PeerPositions.vue'

const props = defineProps({ funds: Array, colors: Array, section: String })
const report = shallowRef(null)
const loading = ref(false)
const controller = new AbortController()
onUnmounted(() => controller.abort())
async function load() {
  loading.value = true
  try {
    const { data } = await fundAPI.comparePeers(props.funds.map(f => f.code), {
      disclosures: true, signal: controller.signal
    })
    report.value = data
  } catch {
    report.value = null
  } finally {
    loading.value = false
  }
}
load()
const profiles = computed(() => (report.value?.profiles || []).map((f, i) => ({
  ...f, name: props.funds[i].name, color: props.colors[i]
})))
</script>

<template>
  <div class="peer-detail ui-card">
    <div v-if="loading" role="status">正在加载基金费率与定期报告…</div>
    <template v-else>
      <div v-if="!report || profiles.some(f => f.missing)" role="status">
        部分基金资料暂时无法获取 <button class="ui-btn" @click="load">重试</button>
      </div>
      <template v-if="report">
        <PeerCosts v-if="section === 'fees'" :profiles="profiles" />
        <PeerPositions v-else-if="section === 'positions'" :profiles="profiles" />
        <PeerOverlap v-else :profiles="profiles" :pairs="report.pairs" />
      </template>
    </template>
  </div>
</template>

<style>
.peer-detail { min-width: 0; padding: 20px; font-size: 13px; }
.peer-detail h3 { font-size: 16px; margin: 0 0 8px; }
.peer-detail p { color: var(--text-secondary); font-size: 12px; line-height: 1.7; margin: 4px 0 14px; }
.peer-detail .split { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 32px; }
.peer-detail .line { display: flex; gap: 8px; align-items: center; justify-content: space-between; }
.peer-detail .fund-label { border-left: 4px solid var(--fund); padding-left: 8px; overflow-wrap: anywhere; }
.peer-detail .bar { display: block; height: 8px; background: var(--bg-muted); border-radius: 3px; overflow: hidden; }
.peer-detail .bar i { display: block; height: 100%; background: var(--fund); }
.peer-detail button { color: inherit; cursor: pointer; font: inherit; }
@media(max-width: 900px) {
  .peer-detail { padding: 14px; }
  .peer-detail .split { grid-template-columns: minmax(0,1fr); gap: 24px; }
}
</style>
