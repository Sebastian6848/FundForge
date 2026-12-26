<template>
  <div
    ref="trackRef"
    class="lg-segmented"
    role="tablist"
    :aria-label="ariaLabel"
    :class="[`lg-segmented--${size}`, { 'lg-segmented--block': block }]"
  >
    <span
      class="lg-segmented-thumb"
      aria-hidden="true"
      :style="thumbStyle"
    ></span>
    <button
      v-for="item in items"
      :key="item.value"
      type="button"
      role="tab"
      :aria-selected="modelValue === item.value"
      class="lg-segmented-item"
      :class="{ 'is-active': modelValue === item.value }"
      @click="select(item.value)"
    >
      <slot name="item" :item="item" :active="modelValue === item.value">
        {{ item.label }}
      </slot>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

export interface SegmentedItem {
  value: string
  label: string
}

const props = withDefaults(defineProps<{
  modelValue: string
  items: SegmentedItem[]
  ariaLabel?: string
  size?: 'sm' | 'md'
  block?: boolean
}>(), {
  ariaLabel: '切换选项',
  size: 'sm',
  block: false
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const trackRef = ref<HTMLElement | null>(null)
const thumbLeft = ref(0)
const thumbWidth = ref(0)
const ready = ref(false)

const activeIndex = computed(() =>
  Math.max(0, props.items.findIndex((i) => i.value === props.modelValue))
)

const thumbStyle = computed(() => ({
  transform: `translate3d(${thumbLeft.value}px, 0, 0)`,
  width: `${thumbWidth.value}px`,
  opacity: thumbWidth.value > 0 ? 1 : 0,
  transition: ready.value
    ? 'transform 0.34s cubic-bezier(0.28, 1.18, 0.38, 1), width 0.28s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.16s ease'
    : 'none'
}))

const measure = () => {
  const track = trackRef.value
  if (!track) return
  const buttons = track.querySelectorAll<HTMLButtonElement>('.lg-segmented-item')
  const activeBtn = buttons[activeIndex.value]
  if (!activeBtn) return
  thumbLeft.value = activeBtn.offsetLeft - 4
  thumbWidth.value = activeBtn.offsetWidth
}

const select = (value: string) => {
  if (value !== props.modelValue) {
    emit('update:modelValue', value)
  }
}

let ro: ResizeObserver | null = null

onMounted(async () => {
  await nextTick()
  measure()
  requestAnimationFrame(() => {
    ready.value = true
  })
  if (trackRef.value) {
    ro = new ResizeObserver(measure)
    ro.observe(trackRef.value)
  }
})

watch([() => props.modelValue, () => props.items], async () => {
  await nextTick()
  measure()
}, { deep: true })

onUnmounted(() => {
  ro?.disconnect()
})
</script>

<style scoped>
.lg-segmented {
  position: relative;
  display: inline-flex;
  align-items: center;
  padding: 4px;
  border-radius: var(--radius-pill);
  background-color: var(--lg-segment-track);
  background-image: var(--lg-rim, none);
  background-size: 100% 100%;
  backdrop-filter: blur(18px) saturate(var(--lg-field-saturate, 2.1)) brightness(var(--lg-field-gain, 1.05));
  -webkit-backdrop-filter: blur(18px) saturate(var(--lg-field-saturate, 2.1)) brightness(var(--lg-field-gain, 1.05));
  box-shadow: var(--shadow-field);
  user-select: none;
  -webkit-user-select: none;
  touch-action: manipulation;
  isolation: isolate;
}

.lg-segmented--block {
  display: flex;
  width: 100%;
}

.lg-segmented--block .lg-segmented-item {
  flex: 1;
}

.lg-segmented-thumb {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 4px;
  border-radius: var(--radius-pill);
  background: var(--lg-segment-thumb);
  box-shadow:
    0 5px 14px rgba(20, 40, 80, 0.14),
    0 1px 3px rgba(20, 40, 80, 0.08),
    inset 0 1.5px 0 rgba(255, 255, 255, 1),
    inset 0 -1px 0 rgba(255, 255, 255, 0.5);
  pointer-events: none;
  z-index: 0;
  will-change: transform, width;
}

html[data-theme="dark"] .lg-segmented-thumb {
  background: rgba(46, 178, 134, 0.28);
  box-shadow:
    0 5px 14px rgba(0, 0, 0, 0.44),
    0 0 0 0.5px rgba(100, 224, 180, 0.28),
    inset 0 1.25px 0 rgba(180, 248, 222, 0.36),
    inset 0 -1px 0 rgba(0, 0, 0, 0.25);
}

.lg-segmented-item {
  position: relative;
  z-index: 1;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-weight: 500;
  border-radius: var(--radius-pill);
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  transition: color 0.18s ease, transform 0.12s ease;
  -webkit-tap-highlight-color: transparent;
}

.lg-segmented--sm .lg-segmented-item {
  height: 26px;
  padding: 0 12px;
  font-size: 12px;
}

.lg-segmented--md .lg-segmented-item {
  height: 30px;
  padding: 0 14px;
  font-size: 12.5px;
}

.lg-segmented-item:hover:not(.is-active) {
  color: var(--text-primary);
}

.lg-segmented-item:active {
  transform: scale(0.96);
}

.lg-segmented-item.is-active {
  color: var(--lg-segment-label);
  font-weight: 600;
}

.lg-segmented-item:focus-visible {
  outline: 2px solid var(--lg-ring);
  outline-offset: -2px;
}

/* Nested inside another glass surface: skip duplicate backdrop blur */
.glass-card .lg-segmented,
.market-section .lg-segmented,
.workspace-topbar .lg-segmented {
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  background-color: var(--lg-within);
}

@media (prefers-reduced-motion: reduce) {
  .lg-segmented-thumb {
    transition: none !important;
  }
}
</style>
