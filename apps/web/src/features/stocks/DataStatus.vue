<template>
  <div
    v-if="resource.failed.value || (resource.pending.value && !resource.response.value)"
    class="status"
    role="status"
  >
    <template v-if="resource.failed.value">
      {{ resource.response.value ? '更新失败，保留上次数据' : '暂无可用数据' }}
      <button class="ui-btn" @click="resource.retry">重试</button>
    </template>
    <template v-else>加载中…</template>
  </div>
</template>
<script setup>
defineProps({ resource: Object })
</script>
