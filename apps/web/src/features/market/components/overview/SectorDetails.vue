<template>
  <div ref="list" class="details">
    <div class="row headings">
      <span>{{ mainland ? '行业 / 细分板块' : '行业' }}</span
      ><span>涨跌幅</span><span>市值占比</span><span>上涨 / 样本</span>
    </div>
    <div v-for="row in rows" :key="row.name">
      <button
        class="row sector"
        :aria-expanded="mainland ? sector === row.name : undefined"
        @click="toggle(row.name, $event.currentTarget)"
      >
        <span><i v-if="mainland" aria-hidden="true"></i>{{ row.name }}</span>
        <b :class="direction(row.pct)">{{ signed(row.pct) }}%</b>
        <span>{{ ((row.cap / total) * 100).toFixed(2) }}%</span>
        <span>{{ row.gainers }} / {{ row.count }}</span>
      </button>
      <div v-if="mainland && sector === row.name" class="groups">
        <p v-if="!row.industries?.length">暂无细分板块数据</p>
        <div v-for="group in row.industries" :key="group.name">
          <button
            class="row industry"
            :aria-expanded="industry === group.name"
            @click="toggleIndustry(group.name, $event.currentTarget)"
          >
            <span><i aria-hidden="true"></i>{{ group.name }}</span>
            <b :class="direction(group.pct)">{{ signed(group.pct) }}%</b>
            <span>{{ ((group.cap / total) * 100).toFixed(2) }}%</span>
            <span>{{ group.gainers }} / {{ group.count }}</span>
          </button>
          <div v-if="industry === group.name" class="members">
            <div class="tools">
              <strong>{{ group.name }} · {{ group.count }} 只</strong>
              <input
                v-model.trim="search"
                type="search"
                aria-label="搜索成分股"
                placeholder="股票名称或代码"
              />
              <button @click="ascending = !ascending">涨跌幅 {{ ascending ? '↑' : '↓' }}</button>
            </div>
            <div class="stocks">
              <RouterLink
                v-for="stock in stocks"
                :key="stock.code"
                :to="{ name: 'stock', params: { code: stock.code } }"
              >
                {{ stock.name || '名称暂缺' }} <b :class="direction(stock.pct)">{{ signed(stock.pct) }}%</b>
              </RouterLink>
            </div>
            <p v-if="!stocks.length">未找到匹配的成分股</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { direction, signed } from './feed'
const props = defineProps({ rows: Array, total: Number, mainland: Boolean })
const emit = defineEmits(['choose'])
const sector = ref('')
const industry = ref('')
const search = ref('')
const ascending = ref(false)
const list = ref(null)
async function reveal(button) {
  await nextTick()
  if (!list.value || !button.isConnected) return
  const box = list.value.getBoundingClientRect()
  const offset = button.getBoundingClientRect().top - box.top
  const heading = list.value.firstElementChild.offsetHeight
  if (offset < heading || offset > box.height / 2) list.value.scrollTop += offset - heading
}
function toggleIndustry(name, button) {
  industry.value = industry.value === name ? '' : name
  if (industry.value) reveal(button)
}
function toggle(name, button) {
  sector.value = sector.value === name ? '' : name
  industry.value = ''
  if (props.mainland && sector.value) reveal(button)
  emit('choose', name)
}
watch(industry, () => {
  search.value = ''
  ascending.value = false
})
const stocks = computed(() => {
  const parent = props.rows.find((r) => r.name === sector.value)
  const group = parent?.industries?.find((g) => g.name === industry.value)
  const matches = (group?.stocks || []).filter((s) =>
    (s.name + s.code).toLowerCase().includes(search.value.toLowerCase())
  )
  return ascending.value ? matches.reverse() : matches
})
</script>
<style scoped>
.details {
  margin: 0 14px;
  max-height: 520px;
  overflow: auto;
  font-size: 12px;
  overflow-anchor: none;
}
.row {
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 2fr) 1fr 1fr 1fr;
  align-items: center;
  text-align: right;
  padding: 10px 12px;
  gap: 6px;
  border-bottom: 1px solid var(--border-subtle);
}
.row span:first-child {
  text-align: left;
  display: flex;
  align-items: center;
  gap: 9px;
  overflow-wrap: anywhere;
}
button {
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  border: 0;
}
.headings {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 11px;
}
i {
  width: 6px;
  height: 6px;
  flex: none;
  border: solid currentColor;
  border-width: 0 1.5px 1.5px 0;
  transform: rotate(-45deg);
}
[aria-expanded='true'] i {
  transform: rotate(45deg);
}
.row:hover,
.row[aria-expanded='true'] {
  background: var(--bg-active);
}
.row[aria-expanded='true'] span:first-child {
  color: var(--accent);
  font-weight: 650;
}
.groups {
  background: var(--bg-subtle);
  box-shadow: inset 2px 0 var(--accent);
}
.industry span:first-child {
  padding-left: 18px;
}
.members {
  margin: 0 10px 8px 22px;
  padding: 10px;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: 8px;
}
.tools {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}
.tools strong {
  margin-right: auto;
}
.tools button {
  color: var(--accent);
}
input {
  width: 135px;
  font: inherit;
  border: 1px solid var(--border-default);
  border-radius: 5px;
  padding: 5px 8px;
  background: var(--bg-subtle);
  color: inherit;
}
.stocks {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(170px, 100%), 1fr));
  gap: 0 16px;
}
a {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  text-decoration: none;
  color: inherit;
  padding: 8px 4px;
  border-top: 1px solid var(--border-subtle);
}
a:hover {
  background: var(--bg-active);
  color: var(--accent);
}
@container (max-width:520px) {
  .details {
    margin: 0 6px;
    font-size: 11px;
  }
  .row {
    grid-template-columns: minmax(0, 1fr) 56px 66px;
    padding: 10px 5px;
    gap: 3px;
  }
  .row > :nth-child(3) {
    display: none;
  }
  .members {
    margin: 0 2px 6px 8px;
  }
  .industry span:first-child {
    padding-left: 9px;
  }
}
</style>
