<template>
  <FundBacktest :fundCode="String(route.params.code || '')" />
</template>

<script setup>
import { useRoute } from 'vue-router'
import FundBacktest from './components/FundBacktest.vue'

const route = useRoute()
</script>
