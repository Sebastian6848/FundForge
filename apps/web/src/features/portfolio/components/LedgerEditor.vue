<script setup>
import { computed, ref } from 'vue'
import InstrumentSearch from '../../../shared/components/InstrumentSearch.vue'
import { loadFundQuote, stockQuote } from '../api'
import { calculatePosition, publishedNav, formatUnits, formatPrice, formatStamp } from '../positions'

const emit = defineEmits(['save'])
const dialog = ref()
const draft = ref({})
const bookMode = ref(false)
const busy = ref(false)
const error = ref('')

const initial = ref()
const quote = ref()
const loading = ref(false)
const security = computed(() => !bookMode.value && ['fund', 'stock'].includes(draft.value.kind))
const isFund = computed(() => draft.value.kind === 'fund')
const position = computed(() => calculatePosition(
  draft.value.amount, draft.value.profit, quote.value?.price, initial.value
))


function reset(kind, item = {}) {
  draft.value = { kind, ...item }
  initial.value = item.code ? item : undefined
  quote.value = null
  loading.value = false
  error.value = ''
}
function open(book, item) {
  bookMode.value = book
  reset(item.kind || 'fund', item)
  if (item.code) getPrice()
  dialog.value.showModal()
}
async function getPrice(item) {
  if (item) Object.assign(draft.value, item)
  const row = draft.value
  loading.value = true
  error.value = ''
  try {
    let price, stamp
    if (row.kind === 'fund') {
      const nav = publishedNav(await loadFundQuote(row.code))
      price = nav.price
      stamp = nav.effectiveNavDate
    } else {
      const { data } = await stockQuote(row.code)
      price = Number(data.data?.price)
      stamp = data.data?.as_of?.replace('T', ' ')
    }
    if (row !== draft.value) return
    if (!Number.isFinite(price) || price <= 0) throw new Error()
    quote.value = { price, stamp }
    if (initial.value) {
      const amount = row.units * price
      row.amount = Number(amount.toFixed(2))
      row.profit = Number((amount - row.units * row.cost).toFixed(2))
    }
  } catch {
    if (row === draft.value) error.value = '暂时无法获取有效价格，请重试'
  } finally {
    if (row === draft.value) loading.value = false
  }
}
function submit() {
  if (busy.value || (security.value && !position.value)) return
  const { kind, name, code, units } = draft.value
  const payload = bookMode.value ? { name } : security.value
    ? { kind, name, code, ...position.value }
    : { kind, name, units }
  busy.value = true
  error.value = ''
  emit('save', payload, message => {
    busy.value = false
    if (message) error.value = message
    else dialog.value.close()
  })
}
defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" @close="reset()" @cancel="busy && $event.preventDefault()">
    <form @submit.prevent="submit">
      <h3>{{ bookMode ? '账本设置' : '持仓设置' }}</h3>
      <label v-if="!bookMode">资产类型
        <select :value="draft.kind" @change="reset($event.target.value)">
          <option value="fund">基金</option><option value="stock">A 股</option><option value="cash">活期现金</option>
        </select>
      </label>
      <label v-if="!security">{{ bookMode ? '账本名称' : '现金账户名称' }}
        <input v-model.trim="draft.name" required maxlength="40" :placeholder="bookMode ? '例如 长期投资' : '例如 工资卡'" />
      </label>
      <label v-if="!bookMode && !security">余额（元）
        <input v-model.number="draft.units" required type="number" min="0.01" step="any" />
      </label>
      <template v-if="security">
        <div class="field">
          {{ isFund ? '基金名称' : '股票名称' }}
          <InstrumentSearch v-if="!draft.code" :key="draft.kind" :picker="draft.kind" @pick="getPrice" />
          <button v-else type="button" class="choice" @click="reset(draft.kind)">
            <span>{{ draft.name }} · {{ draft.code }}</span><b>重选</b>
          </button>
          <small v-if="loading">正在获取{{ isFund ? '公布净值' : '最新报价' }}…</small>
          <small v-else-if="quote">{{ isFund ? '公布净值' : '最新股价' }} {{ formatPrice(quote.price) }} 元<span v-if="quote.stamp">（{{ formatStamp(quote.stamp) }}）</span></small>
          <button v-else-if="draft.code" type="button" class="ui-btn" @click="getPrice()">重试</button>
        </div>
        <label>当前持有金额（元）
          <input v-model.number="draft.amount" required type="number" min="0.01" step="any"
            :disabled="!!initial && !quote" :placeholder="isFund ? '按公布净值填写，不含盘中估算' : '按最新股价填写市值'" />
        </label>
        <label>持有收益（元）
          <input v-model.number="draft.profit" required type="number" step="any" :disabled="!!initial && !quote" placeholder="亏损填负数，无盈亏填 0" />
        </label>
        <p v-if="draft.profit > draft.amount && draft.amount > 0" role="alert">持有收益不能超过持有金额</p>
        <div v-else-if="position" class="preview">
          <span>折算{{ isFund ? '份额' : '股数' }} <b>{{ formatUnits(position.units) }}</b></span>
          <span>成本价 <b>{{ formatPrice(position.cost) }} 元</b></span>
        </div>
      </template>
      <p v-if="error" role="alert">{{ error }}</p>
      <footer>
        <button class="ui-btn" type="button" :disabled="busy" @click="dialog.close()">取消</button>
        <button class="ui-btn ui-btn-primary" :disabled="busy || (security && !position)">保存</button>
      </footer>
    </form>
  </dialog>
</template>

<style scoped>
dialog { margin: auto; width: min(390px, 94vw); background: var(--bg-surface); border: 1px solid var(--border-default); border-radius: 12px; padding: 24px; color: var(--text-primary); }
dialog::backdrop { background: var(--bg-overlay); }
form, label { display: grid; gap: 14px; font-size: 13px; }
label, .field { display: grid; gap: 6px; }
form, label, .field { min-width: 0; grid-template-columns: minmax(0, 1fr); }
.choice, .preview { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--bg-subtle); border-radius: 6px; padding: 10px; }
.choice { cursor: pointer; border: 1px solid var(--border-default); color: inherit; text-align: left; font: inherit; }
.choice b { color: var(--accent); white-space: nowrap; }
small, .preview { color: var(--text-secondary); font-size: 12px; }
.preview { flex-wrap: wrap; }
.preview b { color: var(--text-primary); font-size: 14px; }
.field :deep(.search-results) { max-height: 180px; }
input, select { padding: 9px; background: var(--bg-subtle); color: inherit; border: 1px solid var(--border-default); border-radius: 6px; }
footer { display: flex; justify-content: end; gap: 8px; }
p { color: var(--up); }
</style>
