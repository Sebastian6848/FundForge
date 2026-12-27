<template>
  <svg viewBox="0 0 100 36" preserveAspectRatio="none" aria-hidden="true">
    <polygon :points="'0,36 ' + line + ' 100,36'" fill="currentColor" opacity=".08" />
    <polyline
      :points="line"
      fill="none"
      stroke="currentColor"
      stroke-width="1.4"
      stroke-linejoin="round"
      vector-effect="non-scaling-stroke"
    />
  </svg>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ points: Array })
const line = computed(() => {
  const values = props.points.map((p) => p[1])
  const low = Math.min(...values)
  const range = Math.max(...values) - low
  const start = props.points[0][0]
  const duration = props.points.at(-1)[0] - start
  return props.points
    .map(([ts, price]) =>
      [(100 * (ts - start)) / duration, range ? 34 - (32 * (price - low)) / range : 18].join(',')
    )
    .join(' ')
})
</script>
