<template>
  <UiCard
    title="重仓持股明细"
    :meta="portfolio?.report_date || ''"
    :expandable="expandable"
    :expanded="isExpanded"
    flush
    @expand="$emit('expand')"
  >
    <div v-if="hasStockData" class="holdings-wrap">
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
    </div>
    <div v-else class="empty-wrap">暂无股票持仓数据</div>
  </UiCard>
</template>

<script>
import { computed } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'

export default {
  name: 'FundPortfolio',
  components: { UiCard },
  emits: ['stock-click', 'expand'],
  props: {
    portfolio: { type: Object, default: () => ({}) },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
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
        item.industry || item.industry_name || item.industryName || item.sector || item.sector_name || '未识别'
      const normalizeRatio = (value) => {
        if (value == null || value === '') return null
        const num = Number(String(value ?? '').replace('%', ''))
        return Number.isFinite(num) && num >= 0 ? num : null
      }

      if (codes.length > 0 && typeof codes[0] === 'object' && codes[0] !== null) {
        return codes.map(item => ({
          ...item,
          ratio: normalizeRatio(item.ratio ?? item.position ?? item.hold_ratio),
          industryText: displayIndustry(item)
        }))
      }

      const holdings = []
      for (let i = 0; i < codes.length; i += 3) {
        if (i + 2 < codes.length) {
          holdings.push({
            code: codes[i],
            name: codes[i + 1],
            ratio: normalizeRatio(codes[i + 2]),
            industryText: '未识别'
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

    const hasStockData = computed(() => stockList.value.length > 0)
    const hasRatioData = computed(() => stockList.value.some(stock => stock.ratio != null))
    const maxRatio = computed(() => Math.max(...stockList.value.map(s => Number(s.ratio) || 0), 10))

    const formatRatio = (value) => {
      return value != null ? `${value.toFixed(2)}%` : '—'
    }

    return {
      stockList,
      hasStockData,
      hasRatioData,
      maxRatio,
      formatRatio,
      formatValue
    }
  }
}
</script>

<style scoped>
.holdings-wrap {
  flex: 1;
  overflow-y: auto;
}

.holdings-table th,
.holdings-table td {
  padding: 5px 6px;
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
