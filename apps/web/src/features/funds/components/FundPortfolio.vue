<template>
  <div class="portfolio-card">
    <div class="card-header">
      <h3>重仓持仓明细</h3>
    </div>
    <div class="card-body">
      <!-- 股票持仓 -->
      <div class="portfolio-content">
        <div v-if="hasStockData" class="stock-list">
          <div class="portfolio-header">
            <span class="col-rank">排名</span>
            <span class="col-code">代码</span>
            <span class="col-name">名称</span>
            <span v-if="hasRatioData" class="col-ratio">占比</span>
            <span class="col-industry">行业</span>
          </div>
          <div
            v-for="(stock, index) in stockList"
            :key="stock.code || index"
            class="portfolio-item stock-clickable"
            @click.stop="$emit('stock-click', stock)"
            title="点击查看个股详情"
          >
            <span class="col-rank">{{ index + 1 }}</span>
            <span class="col-code">{{ stock.code }}</span>
            <span class="col-name">{{ stock.name }}</span>
            <span v-if="hasRatioData" class="col-ratio">
              <span class="ratio-text">{{ formatRatio(stock.ratio) }}</span>
              <span class="ratio-track">
                <span class="ratio-fill" :style="{ width: Math.min(Number(stock.ratio || 0) * 8, 100) + '%' }"></span>
              </span>
            </span>
            <span class="col-industry" :title="stock.industryText">{{ stock.industryText }}</span>
          </div>
        </div>
        <div v-else class="no-data">
          <p>暂无股票持仓数据</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed } from 'vue'

export default {
  name: 'FundPortfolio',
  emits: ['stock-click'],
  props: {
    portfolio: {
      type: Object,
      default: () => ({})
    }
  },
  setup(props) {
    // 解析持仓数据
    const parseHoldings = (codes) => {
      if (!codes || !Array.isArray(codes)) return []

      const displayIndustry = (item = {}) => {
        return item.industry || item.industry_name || item.industryName || item.sector || item.sector_name || '未识别'
      }

      const normalizeRatio = (value) => {
        const num = Number(String(value ?? '').replace('%', ''))
        return Number.isFinite(num) && num > 0 ? num : null
      }
      
      // 如果数据已经是对象列表(新格式)，直接返回
      if (codes.length > 0 && typeof codes[0] === 'object' && codes[0] !== null) {
        return codes.map(item => ({
          ...item,
          ratio: normalizeRatio(item.ratio ?? item.position ?? item.hold_ratio),
          industryText: displayIndustry(item)
        }))
      }

      const holdings = []
      // 旧格式: 每3个元素为一组: [代码, 名称, 占比]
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

    // 优先使用最新数据 (stock_codes_new)，否则使用旧数据
    const stockList = computed(() => {
      const newCodes = props.portfolio?.stock_codes_new
      const oldCodes = props.portfolio?.stock_codes
      return parseHoldings(newCodes?.length ? newCodes : oldCodes)
    })

    const hasStockData = computed(() => stockList.value.length > 0)
    const hasRatioData = computed(() => stockList.value.some(stock => Number(stock.ratio) > 0))

    const formatRatio = (value) => {
      const num = Number(value)
      return Number.isFinite(num) && num > 0 ? `${num.toFixed(2)}%` : '-'
    }

    return {
      stockList,
      hasStockData,
      hasRatioData,
      formatRatio
    }
  }
}
</script>

<style scoped>
.portfolio-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.card-header {
  background: transparent;
  border-bottom: 1px solid var(--glass-border-subtle);
  padding: 13px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-shrink: 0;
}

.card-header h3 {
  margin: 0;
  color: var(--text-primary);
  font-size: 14.5px;
  font-weight: 700;
}

.card-body {
  padding: 10px 12px;
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.portfolio-content {
  flex: 1;
  overflow-y: auto;
  padding-right: 4px;
}

.portfolio-header {
  display: flex;
  padding: 8px 6px;
  border-bottom: 1px solid var(--glass-border-subtle);
  font-weight: 600;
  color: var(--text-tertiary);
  font-size: 11px;
  position: sticky;
  top: 0;
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-sm);
  border-radius: var(--radius-xs) var(--radius-xs) 0 0;
}

.portfolio-item {
  display: flex;
  padding: 8px 6px;
  border-bottom: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-xs);
  align-items: center;
  font-size: 12px;
}

.stock-clickable {
  cursor: pointer;
  transition: background-color 0.15s ease, transform 0.15s ease;
}

.stock-clickable:hover {
  background: var(--glass-bg-hover);
  transform: translateX(2px);
}

.col-rank {
  width: 36px;
  text-align: center;
  color: var(--text-tertiary);
  font-weight: 600;
  margin: 0 6px;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.portfolio-item .col-rank {
  width: 22px;
  height: 22px;
  line-height: 22px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  border-radius: 50%;
  font-size: 11px;
  display: inline-block;
  text-align: center;
}

.portfolio-item:nth-child(2) .col-rank { background: linear-gradient(135deg, #f6c95c, #e59624); border-color: transparent; color: #fff; }
.portfolio-item:nth-child(3) .col-rank { background: linear-gradient(135deg, #c2ccd8, #94a3b8); border-color: transparent; color: #fff; }
.portfolio-item:nth-child(4) .col-rank { background: linear-gradient(135deg, #e0a672, #b87333); border-color: transparent; color: #fff; }

.col-code {
  width: 64px;
  color: var(--accent-primary);
  font-variant-numeric: tabular-nums;
  font-size: 11.5px;
  font-weight: 600;
  flex-shrink: 0;
}

.col-name {
  flex: 1;
  min-width: 82px;
  color: var(--text-primary);
  font-weight: 600;
  padding-right: 8px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.col-ratio {
  width: 66px;
  color: var(--text-primary);
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  text-align: right;
  padding-right: 10px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
}

.ratio-track {
  width: 44px;
  height: 3px;
  border-radius: var(--radius-pill);
  background: var(--glass-border-subtle);
  overflow: hidden;
}

.ratio-fill {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background: var(--accent-primary);
}

.col-industry {
  width: 72px;
  text-align: left;
  color: var(--text-tertiary);
  font-size: 11px;
  flex-shrink: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.no-data {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--text-tertiary);
}
</style>
 
