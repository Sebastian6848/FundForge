<template>
  <UiCard :expandable="expandable" :expanded="isExpanded" flush @expand="$emit('expand', mode)">
    <template #title>
      <h3 class="heading">
        <select v-if="tabs.length > 1" aria-label="重仓视图" :value="active.value" @change="mode = $event.target.value">
          <option v-for="tab in tabs" :key="tab.value" :value="tab.value">{{ titles[tab.value] }}</option>
        </select>
        <template v-else>{{ titles[active?.value] || titles.list }}</template>
      </h3>
      <select v-if="dates?.length" class="report" aria-label="持仓报告期" :value="report" @change="$emit('update:report', $event.target.value)">
        <option v-for="d in dates" :key="d">{{ d }}</option>
      </select>
      <span v-else class="report">{{ portfolio?.report_date }}</span>
    </template>
    <div v-if="status" class="empty-wrap" role="status">{{ status }}</div>
    <div v-else-if="mode === 'industry'" class="holdings-wrap groups">
      <p>仅统计有占比的披露重仓股 · 合计占净值 {{ formatRatio(total) }}</p>
      <details v-for="group in industries" :key="group.name">
        <summary>
          {{ group.name }} · {{ group.stocks.length }} 只
          <strong>{{ formatRatio(group.ratio) }}</strong>
          <i :style="{ width: (group.ratio / industries[0].ratio) * 100 + '%' }"></i>
        </summary>
        <button v-for="stock in group.stocks" :key="stock.code" @click="$emit('stock-click', stock)">
          {{ stock.name }} · {{ stock.code }} <strong>{{ formatRatio(stock.ratio) }}</strong>
        </button>
      </details>
    </div>
    <TableViewport v-else-if="active?.value === 'list'" :key="report" class="holdings-wrap">
      <table class="ui-data-table holdings-table">
        <thead>
          <tr>
            <th class="col-rank">#</th>
            <th>股票</th>
            <th v-if="hasRatioData" class="text-right">占比</th>
            <th class="text-right" title="持仓占净值比例变动，单位为百分点">占比变动<small>（百分点）</small></th>
            <th class="text-right">持仓市值<small>（万元）</small></th>
            <th class="text-right col-ind">行业</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(stock, index) in stockList"
            :key="stock.code || index"
            class="holding-row"
            tabindex="0"
            @keydown.enter="$emit('stock-click', stock)"
            title="点击查看个股详情"
            @click="$emit('stock-click', stock)"
          >
            <td class="col-rank">
              <span class="rank-num" :class="{ 'is-top': index < 3 }">{{ index + 1 }}</span>
            </td>
            <td class="col-stock">
              <div class="stock-name" :title="stock.name">{{ stock.name }}</div>
              <div class="stock-code tabular-nums">{{ stock.code }}</div>
            </td>
            <td v-if="hasRatioData" class="text-right col-ratio">
              <span class="ratio-val tabular-nums">{{ formatRatio(stock.ratio) }}</span>
              <span class="ratio-track">
                <span
                  class="ratio-fill"
                  :style="{ width: Math.min((Number(stock.ratio || 0) / maxRatio) * 100, 100) + '%' }"
                ></span>
              </span>
            </td>
            <td class="text-right">
              <span :class="{ 'ui-text-up': stock.change_pct_points > 0, 'ui-text-down': stock.change_pct_points < 0 }">
                {{ formatValue(stock.change_pct_points, true) }}
              </span>
            </td>
            <td class="text-right">{{ formatValue(stock.market_value_10k_cny) }}</td>
            <td class="text-right col-ind" :title="stock.industryText">
              <span class="ind-tag">{{ stock.industryText }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </TableViewport>
    <div v-else-if="active" class="holding-list">
      <DetailTable :key="report + active.value" :title="active.label + '明细'"
        :rows="securities" :columns="columns" sort-key="" primary="ratio" />
    </div>
    <div v-else class="empty-wrap">暂无持仓数据</div>
  </UiCard>
</template>

<script>
import DetailTable from '../../../../shared/tables/DetailTable.vue'
import { computed, ref, watch } from 'vue'
import TableViewport from '../../../../shared/tables/TableViewport.vue'
import UiCard from '../../../../shared/components/UiCard.vue'

export default {
  name: 'FundPortfolio',
  components: { DetailTable, UiCard, TableViewport },
  emits: ['stock-click', 'expand', 'update:report'],
  props: {
    initialView: String,
    dates: Array,
    report: String,
    status: String,
    portfolio: { type: Object, default: () => ({}) },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false },
  },
  setup(props) {
    const formatValue = (value, signed = false) => {
      if (value == null || value === '' || !Number.isFinite(Number(value))) return '—'
      return Number(value).toLocaleString('zh-CN', {
        minimumFractionDigits: 2, maximumFractionDigits: 2,
        signDisplay: signed ? 'exceptZero' : 'auto'
      })
    }
    const parseHoldings = (codes) => {
      if (!codes || !Array.isArray(codes)) return []
      const displayIndustry = (item = {}) =>
        item.industry ||
        item.industry_name ||
        item.industryName ||
        item.sector ||
        item.sector_name ||
        '未识别'
      const normalizeRatio = (value) => {
        if (value == null || value === '') return null
        const num = Number(String(value ?? '').replace('%', ''))
        return Number.isFinite(num) && num >= 0 ? num : null
      }

      if (codes.length > 0 && typeof codes[0] === 'object' && codes[0] !== null) {
        return codes.map((item) => ({
          ...item,
          ratio: normalizeRatio(item.ratio ?? item.position ?? item.hold_ratio),
          industryText: displayIndustry(item),
        }))
      }

      const holdings = []
      for (let i = 0; i < codes.length; i += 3) {
        if (i + 2 < codes.length) {
          holdings.push({
            code: codes[i],
            name: codes[i + 1],
            ratio: normalizeRatio(codes[i + 2]),
            industryText: '未识别',
          })
        }
      }
      return holdings
    }

    const stockList = computed(() => {
      const newCodes = props.portfolio?.stock_codes_new
      const oldCodes = props.portfolio?.stock_codes
      return parseHoldings(newCodes?.length ? newCodes : oldCodes)
    })

    const mode = ref(props.initialView || 'list')
    watch(stockList, () => {
      mode.value = 'list'
    })
    const industries = computed(() => {
      const groups = new Map()
      for (const stock of stockList.value) {
        if (!(stock.ratio > 0)) continue
        const name = stock.industryText
        if (!groups.has(name)) groups.set(name, { name, stocks: [], ratio: 0 })
        const group = groups.get(name)
        group.stocks.push(stock)
        group.ratio += stock.ratio
      }
      return [...groups.values()].sort((a, b) => b.ratio - a.ratio)
    })
    const total = computed(() => industries.value.reduce((sum, group) => sum + group.ratio, 0))
    const bonds = computed(() => {
      const p = props.portfolio
      return parseHoldings(p?.bond_codes_new?.length ? p.bond_codes_new : p?.bond_codes)
    })
    const funds = computed(() => parseHoldings(props.portfolio?.fund_codes))
    const tabs = computed(() => [
      ...(stockList.value.length ? [{ value: 'list', label: '持股' }] : []),
      ...(industries.value.length ? [{ value: 'industry', label: '行业' }] : []),
      ...(bonds.value.length ? [{ value: 'bond', label: '债券' }] : []),
      ...(funds.value.length ? [{ value: 'fund', label: '基金' }] : []),
    ])
    const active = computed(() => tabs.value.find((t) => t.value === mode.value) || tabs.value[0])
    const securities = computed(() => {
      const list = active.value?.value === 'bond' ? bonds.value : funds.value
      return list.map((r, i) => ({ ...r, rank: i + 1 }))
    })
    const columns = computed(() => [
      ['name', active.value?.label || '证券', 'security'],
      ['ratio', '占净值', 'ratio'],
      ['change_pct_points', '变动 / 点', 'delta'],
      ['market_value_10k_cny', '市值 / 万元', 'number'],
      ['market', '市场'],
    ].filter(([k]) => k === 'name' || securities.value.some((row) => row[k] != null)))
    const formatRatio = (value) => {
      return value != null ? `${value.toFixed(2)}%` : '—'
    }

    return {
      mode,
      titles: { list: '重仓持股明细', industry: '行业分布', bond: '债券持仓', fund: '基金持仓' },
      stockList,
      hasRatioData: computed(() => stockList.value.some(stock => stock.ratio != null)),
      maxRatio: computed(() => Math.max(...stockList.value.map(s => Number(s.ratio) || 0), 10)),
      formatValue,
      industries,
      total,
      tabs,
      active,
      securities,
      columns,
      formatRatio,
    }
  },
}
</script>

<style scoped>
.heading { margin: 0; font-size: 15px; white-space: nowrap; }
select { border: none; padding: 0; background: var(--bg-surface); color: inherit; font: inherit; cursor: pointer; }
.report { font-size: 12px; color: var(--text-secondary); }
.holdings-wrap { flex: 1; min-height: 0; max-height: none; border: none; border-radius: 0; }
.groups {
  overflow: auto;
  padding: 8px 18px;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}
.groups p {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}
.groups summary {
  padding: 9px 0;
  cursor: pointer;
}
.groups strong {
  float: right;
}
.groups i {
  display: block;
  height: 6px;
  margin-top: 6px;
  background: var(--accent);
  border-radius: 4px;
}
.groups button {
  display: block;
  width: 100%;
  text-align: left;
  background: var(--bg-subtle);
  color: var(--text-secondary);
  border: none;
  padding: 8px;
  cursor: pointer;
}
.groups button:hover {
  color: var(--accent);
}
.holding-list {
  flex: 1;
  min-height: 0;
  padding: 6px 10px;
}
.holdings-table th,
.holdings-table td {
  padding: 4px 5px;
  white-space: nowrap;
}
.holdings-table .text-right { text-align: right; }
.holdings-table th small {
  display: block;
  font-weight: 400;
  color: var(--text-secondary);
  font-size: 10px;
}

.holding-row {
  cursor: pointer;
}

.col-rank {
  width: 28px;
  text-align: center;
  padding-left: 8px !important;
  padding-right: 4px !important;
}

.rank-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: var(--radius-xs);
  font-size: 11px;
  font-weight: 600;
  color: var(--text-tertiary);
  background: transparent;
}

.rank-num.is-top {
  color: var(--accent);
  background: var(--accent-soft);
}

.col-stock {
  max-width: 120px;
}

.stock-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.22;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-code {
  font-size: 10.5px;
  color: var(--text-tertiary);
  line-height: 1.2;
}

.col-ratio {
  width: 62px;
}

.ratio-val {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.25;
}

.ratio-track {
  display: inline-block;
  width: 48px;
  height: 3px;
  border-radius: 2px;
  background: var(--bg-muted);
  overflow: hidden;
  vertical-align: middle;
}

.ratio-fill {
  display: block;
  height: 100%;
  background: var(--accent);
  border-radius: 2px;
}

.col-ind {
  width: 76px;
  padding-right: 16px !important;
}

.ind-tag {
  display: inline-block;
  max-width: 88px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11px;
  color: var(--text-secondary);
}

.empty-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-tertiary);
  font-size: 13px;
  padding: 40px 16px;
}
</style>
