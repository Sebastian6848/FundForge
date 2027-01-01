<script setup>
import { inject, onBeforeUnmount, onMounted, onUpdated, ref } from 'vue'
import { fitColumns } from './rows'

defineOptions({ inheritAttrs: false })
const props = defineProps({ priority: Array })
const card = inject('tableCard', null)
const dialog = ref()
const enlarged = ref(false)
const clipped = ref(false)
const title = ref('')
let lastWidth = 0

function fit() {
  const el = pane.value
  const table = el?.querySelector('table')
  if (!table || !el.clientWidth) return
  lastWidth = el.clientWidth
  const headers = [...table.tHead.rows[0].cells]
  title.value = table.getAttribute('aria-label') || '持仓明细'
  const full = enlarged.value || card?.expanded
  const keys = headers.map((th, i) => th.dataset.field || String(i))
  const rows = [...table.rows]
  for (const cell of table.querySelectorAll('th[hidden], td[hidden]')) cell.hidden = false
  table.classList.remove('has-launch')
  // Ask the browser for the minimum widths with actual values, fonts and units.
  table.style.width = '1px'
  const widths = headers.map(th => th.getBoundingClientRect().width)
  table.style.removeProperty('width')
  const overflow = Math.ceil(widths.reduce((a, b) => a + b, 0)) > lastWidth
  clipped.value = overflow && !full && !card?.expandable
  if (overflow && !full) {
    const shown = fitColumns(keys, widths, lastWidth - (clipped.value ? 32 : 6), props.priority)
    for (const row of rows) {
      for (const cell of row.cells) cell.hidden = !shown.has(cell.cellIndex)
    }
    if (clipped.value) table.classList.add('has-launch')
  }
  measure()
}
function open() {
  dialog.value.showModal()
  enlarged.value = true
}
onUpdated(fit)

// Keep native table sizing and sticky cells. The two scrollbar tracks cover
// only the scrollable rows and columns, leaving the frozen cells untouched.
const pane = ref()
const vertical = ref()
const horizontal = ref()
let observer

function syncTracks() {
  vertical.value.scrollTop = pane.value.scrollTop
  horizontal.value.scrollLeft = pane.value.scrollLeft
}
function measure() {
  const el = pane.value
  const head = el.querySelector('thead')
  const first = head?.querySelector('th')
  const top = head?.offsetHeight || 0
  const left = first && getComputedStyle(first).left === '0px' ? first.offsetWidth : 0
  const y = vertical.value
  const x = horizontal.value
  x.hidden = el.scrollWidth <= el.clientWidth
  y.hidden = el.scrollHeight <= el.clientHeight
  y.style.top = top + 'px'
  x.style.left = left + 'px'
  y.firstElementChild.style.height = y.clientHeight + el.scrollHeight - el.clientHeight + 'px'
  x.firstElementChild.style.width = x.clientWidth + el.scrollWidth - el.clientWidth + 'px'
  syncTracks()
}
onMounted(() => {
  observer = new ResizeObserver(() => {
    if (pane.value.clientWidth !== lastWidth) fit()
    else measure()
  })
  observer.observe(pane.value)
  pane.value.querySelectorAll('table, thead, th:first-child').forEach(el => observer.observe(el))
})
onBeforeUnmount(() => observer?.disconnect())
defineExpose({ reset: () => { pane.value.scrollTop = 0 } })
</script>

<template>
  <dialog v-if="!card?.expandable && !card?.expanded" ref="dialog" :aria-label="title"
    @close="enlarged = false" @click.self="dialog.close()">
    <header><strong>{{ title }}</strong><button aria-label="关闭弹窗" @click="dialog.close()">×</button></header>
  </dialog>
  <Teleport :disabled="!enlarged" :to="dialog || 'body'">
    <div class="table-frame" :class="[{ full: enlarged || card?.expanded }, $attrs.class]">
      <button v-if="clipped" class="launch" type="button" title="放大查看全部字段" aria-label="放大查看全部字段" @click="open">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
        </svg>
      </button>
      <div ref="pane" class="viewport" @scroll="syncTracks"><slot /></div>
      <div ref="vertical" hidden aria-hidden="true" tabindex="-1" class="vertical"
        @scroll="pane.scrollTop = $event.target.scrollTop"><div /></div>
      <div ref="horizontal" hidden aria-hidden="true" tabindex="-1" class="horizontal"
        @scroll="pane.scrollLeft = $event.target.scrollLeft"><div /></div>
    </div>
  </Teleport>
</template>

<style scoped>
dialog {
  width: min(97vw, 1560px);
  max-width: 97vw;
  margin: auto;
  padding: 0 10px 10px;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  background: var(--bg-surface);
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
dialog::backdrop { background: var(--bg-overlay); }
dialog header { display: flex; align-items: center; justify-content: space-between; height: 48px; font-size: 15px; }
dialog button, .launch {
  display: grid;
  place-items: center;
  border: 0;
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  width: 28px;
  height: 28px;
  font-size: 21px;
}
.launch { position: absolute; top: 1px; right: 1px; z-index: 5; }
.launch:hover, dialog button:hover { color: var(--accent); background: var(--accent-soft); }
.table-frame.full { max-height: 76vh; }
.viewport :deep(.has-launch tr > :nth-last-child(1 of :not([hidden]))) { padding-right: 34px; }
.viewport :deep([hidden]) { display: none !important; }

.table-frame {
  position: relative;
  display: flex;
  min-height: 0;
  max-height: 460px;
  border: 1px solid var(--border-default);
  border-radius: 10px;
  overflow: hidden;
}
.viewport { width: 100%; overflow: auto; scrollbar-width: none; }
.viewport::-webkit-scrollbar { display: none; }
.vertical, .horizontal { position: absolute; z-index: 4; right: 0; bottom: 0; scrollbar-width: thin; }
.vertical { width: 10px; overflow: hidden scroll; }
.horizontal { height: 10px; overflow: scroll hidden; }
.table-frame:has(.horizontal:not([hidden])) .viewport { padding-bottom: 10px; }
.table-frame:has(.horizontal:not([hidden])) .vertical { bottom: 10px; }
.table-frame:has(.vertical:not([hidden])) .horizontal { right: 10px; }
.vertical > div { width: 1px; }
.horizontal > div { height: 1px; }
</style>
