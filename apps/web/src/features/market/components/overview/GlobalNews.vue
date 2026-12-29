<template>
  <section class="ui-card intelligence">
    <header>
      <strong>全球财经</strong>
      <select v-model="source" aria-label="新闻来源">
        <option value="">全部来源</option>
        <option v-for="name in sources" :key="name">{{ name }}</option>
      </select>
      <button class="ui-btn" :disabled="loading" @click="refresh">{{ loading ? '同步中' : '刷新' }}</button>
    </header>
    <SegmentedControl v-model="category" :items="categories" block aria-label="情报分类" size="xs" />
    <input v-model.trim="search" type="search" placeholder="搜索标题或来源" aria-label="搜索全球新闻" />
    <small v-if="failed || result?.missing?.length">{{
      failed ? '国际新闻更新失败' : result.missing.join('、') + ' 暂不可用'
    }}</small>
    <small v-if="includeFlash && flash.failed.value">国内快讯更新失败</small>
    <div :key="category + source + search" class="stories">
      <article v-for="item in filtered" :key="item.link || item.key">
        <small>
          <b>{{ item.source }}{{ item.link ? '' : ' · 快讯' }}</b>
          {{
            item.time
              ? new Date(item.time).toLocaleString('zh-CN', {
                  month: '2-digit',
                  day: '2-digit',
                  hour: '2-digit',
                  minute: '2-digit'
                })
              : ''
          }}
          {{ item.stale ? '缓存' : '' }} {{ item.link ? '↗' : '' }}
        </small>
        <a v-if="externalLink(item.link)" :href="externalLink(item.link)" target="_blank" rel="noopener noreferrer">{{ item.title }}</a>
        <details
          v-else-if="
            (item.evaluate && item.evaluate !== item.title) ||
            item.related_stocks?.length ||
            item.title.length > 72
          "
        >
          <summary>{{ item.title.length > 72 ? item.title.slice(0, 72) + '…' : item.title }}</summary>
          <p v-if="item.title.length > 72">{{ item.title }}</p>
          <p v-if="item.evaluate && item.evaluate !== item.title">{{ item.evaluate }}</p>
          <span v-for="stock in item.related_stocks" :key="stock.code"
            >{{ stock.name }} {{ stock.ratio }}
          </span>
        </details>
        <span v-else>{{ item.title }}</span>
      </article>
      <p v-if="!filtered.length">{{ loading ? '正在获取新闻…' : '暂无匹配新闻' }}</p>
      <button
        v-if="includeFlash && more && flash.result.value?.hasMore"
        class="ui-btn"
        :disabled="paging"
        @click="loadMore"
      >
        {{ paging ? '加载中…' : pageFailed ? '加载失败，重试' : '加载更多快讯' }}
      </button>
    </div>
  </section>
</template>
<script setup>
import { externalLink } from '../../../../shared/content'
import { computed, ref, watch } from 'vue'
import { marketAPI } from '../../api'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import { useFeed } from './feed'
const world = useFeed(marketAPI.worldNews, 180000)
const { result, failed } = world
const flash = useFeed(() => marketAPI.getFlashNews(30), 30000)
const loading = computed(() => world.loading.value || flash.loading.value)
function refresh() {
  world.refresh()
  flash.refresh()
}
const source = ref('')
const category = ref('全部')
const categories = ['全部', '市场', '财经', '央行', '中文'].map((label) => ({ value: label, label }))
watch(category, () => {
  source.value = ''
})
const search = ref('')
const includeFlash = computed(() => ['全部', '中文'].includes(category.value))
const older = ref([])
const page = ref(1)
const more = ref(true)
const paging = ref(false)
const pageFailed = ref(false)
async function loadMore() {
  if (paging.value) return
  paging.value = true
  pageFailed.value = false
  try {
    const { data } = await marketAPI.getFlashNews(30, page.value + 1)
    if (!data.success) throw new Error()
    older.value.push(...data.data)
    page.value++
    more.value = Boolean(data.hasMore && data.data.length)
  } catch {
    pageFailed.value = true
  } finally {
    paging.value = false
  }
}
const stories = computed(() => {
  const items = (result.value?.data || [])
    .filter((item) => category.value === '全部' || item.category === category.value)
    .map((item) => ({ ...item, time: Date.parse(item.published) }))
  if (!includeFlash.value) return items
  const seen = new Set(items.map((item) => item.title))
  for (const item of [...(flash.result.value?.data || []), ...older.value]) {
    if (!item.title || seen.has(item.title)) continue
    seen.add(item.title)
    const stamp = (item.publish_time || '').replace(' ', 'T')
    const time = Date.parse(/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?$/.test(stamp) ? stamp + '+08:00' : stamp)
    items.push({
      ...item,
      key: item.publish_time + item.title,
      time: time || 0,
      source: item.source || '国内',
      stale: flash.result.value?.source === 'stale_cache'
    })
  }
  return items.sort((a, b) => b.time - a.time)
})
const sources = computed(() => [...new Set(stories.value.map((item) => item.source))])
const filtered = computed(() =>
  stories.value.filter(
    (item) =>
      (!source.value || item.source === source.value) &&
      (item.title + ' ' + item.source).toLowerCase().includes(search.value.toLowerCase())
  )
)
</script>
<style scoped>
.intelligence {
  display: flex;
  flex-direction: column;
  padding: 16px;
  gap: 12px;
  font-size: 14px;
}
header,
small {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
small {
  color: var(--text-secondary);
  font-size: 11px;
  margin-bottom: 5px;
}
input,
select {
  background: var(--bg-subtle);
  color: inherit;
  border: 1px solid var(--border-default);
  border-radius: 6px;
  font-size: 12px;
  padding: 7px;
}
select {
  margin-left: auto;
  max-width: 108px;
}
.stories {
  overflow: auto;
  padding-right: 5px;
}
a,
summary {
  color: inherit;
  text-decoration: none;
  cursor: pointer;
}
details p {
  color: var(--text-secondary);
  font-weight: 400;
  line-height: 1.7;
}
article {
  display: block;
  text-decoration: none;
  padding: 12px 0;
  line-height: 1.45;
  font-size: 13px;
  font-weight: 500;
  border-bottom: 1px solid var(--border-subtle);
  overflow-wrap: anywhere;
}
a:hover,
summary:hover,
b {
  color: var(--accent);
}
</style>
