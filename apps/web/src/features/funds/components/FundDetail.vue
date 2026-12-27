<template>
  <div class="fund-detail">
    <FundBasicInfo
      v-if="fundDetail"
      :fundCode="currentFundCode"
      :fundData="fundDetail"
      :riskMetrics="riskMetrics"
    />

    <div v-if="fundDetail" class="bento-grid">
      <!-- Row 1: 主走势图 (8) + 前十大持仓 (4) -->
      <div class="span-8 bento-row-1">
        <section v-if="fundDetail.money_market" class="income-card ui-card">
          <header class="income-header">
            <h3>货币基金收益</h3>
            <span>近 90 个披露日</span>
          </header>
          <div class="income-body">
            <p v-if="!income.length" class="income-empty">暂无收益数据</p>
            <table v-else class="ui-data-table">
              <thead>
                <tr>
                  <th>日期</th>
                  <th class="text-right">万份收益（元）</th>
                  <th class="text-right">七日年化</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in income" :key="row.date">
                  <td>{{ row.date }}</td>
                  <td class="text-right">{{ row.value }}</td>
                  <td class="text-right">{{ row.yield }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <FundChart
          v-else
          :netWorthTrend="processedNetWorthTrend"
          :acWorthTrend="processedAcWorthTrend"
          :grandTotal="fundDetail.total_return_trend"
        />
      </div>

      <div class="span-4 bento-row-1">
        <FundPortfolio
          :portfolio="fundDetail.portfolio"
          :expandable="true"
          @stock-click="handleStockClick"
          @expand="openModal('portfolio')"
        />
      </div>

      <!-- Row 2: 档案与费率 / 公募研究 (12) -->
      <div v-if="fundDetail._data_source?.sections" class="span-12">
        <FundResearch :key="currentFundCode" :detail="fundDetail" />
      </div>

      <!-- Row 3: 同类排名 (6) + 基金经理能力 (6) -->
      <div class="span-6 bento-row-2">
        <FundRankingTrend
          :rateInSimilarType="fundDetail.ranking_trend"
          :rateInSimilarPercent="fundDetail.ranking_percentage"
          :expandable="true"
          @expand="openModal('ranking')"
        />
      </div>
      <div class="span-6 bento-row-2">
        <FundManagerInfo
          :fundManagers="fundDetail.fund_managers"
          :expandable="true"
          @expand="openModal('manager')"
        />
      </div>

      <!-- Row 4: 资产配置 (4) + 持有人结构 (4) + 规模变动 (4) -->
      <div class="span-4 bento-row-3">
        <FundAssetAllocation
          :assetAllocation="fundDetail.asset_allocation"
          :expandable="true"
          @expand="openModal('asset')"
        />
      </div>
      <div class="span-4 bento-row-3">
        <FundHolderStructure
          :holderStructure="fundDetail.holder_structure"
          :expandable="true"
          @expand="openModal('holder')"
        />
      </div>
      <div class="span-4 bento-row-3">
        <FundScaleChange
          :fluctuationScale="fundDetail.scale_fluctuation"
          :expandable="true"
          @expand="openModal('scale')"
        />
      </div>

      <!-- Row 5: 申购赎回 (7) + 综合诊断 (5，左右结构更饱满) -->
      <div class="span-7 bento-row-4">
        <FundSubscription
          :subscriptionRedemption="fundDetail.subscription_redemption"
          :expandable="true"
          @expand="openModal('subscription')"
        />
      </div>
      <div class="span-5 bento-row-4">
        <FundAbilityEval
          :performanceEvaluation="fundDetail.performance_evaluation"
          :expandable="true"
          @expand="openModal('ability')"
        />
      </div>

      <!-- Row 6: 同类绩优基金 (12) -->
      <div class="span-12">
        <FundSameType
          :sameTypeFunds="fundDetail.same_type_funds"
          :expandable="true"
          @fund-select="handleSameTypeFundSelect"
          @expand="openModal('sametype')"
        />
      </div>
    </div>

    <!-- 放大模态框 -->
    <div v-if="modalVisible" class="modal-overlay" @click.self="closeModal">
      <div class="modal-content">
        <button type="button" class="modal-close" @click="closeModal" aria-label="关闭弹窗">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        </button>
        <div class="modal-body">
          <FundRankingTrend
            v-if="modalType === 'ranking'"
            :rateInSimilarType="fundDetail.ranking_trend"
            :rateInSimilarPercent="fundDetail.ranking_percentage"
            :isExpanded="true"
          />
          <FundAssetAllocation
            v-if="modalType === 'asset'"
            :assetAllocation="fundDetail.asset_allocation"
            :isExpanded="true"
          />
          <FundHolderStructure
            v-if="modalType === 'holder'"
            :holderStructure="fundDetail.holder_structure"
            :isExpanded="true"
          />
          <FundScaleChange
            v-if="modalType === 'scale'"
            :fluctuationScale="fundDetail.scale_fluctuation"
            :isExpanded="true"
          />
          <FundPortfolio
            v-if="modalType === 'portfolio'"
            :portfolio="fundDetail.portfolio"
            :isExpanded="true"
            @stock-click="handleStockClick"
          />
          <FundManagerInfo
            v-if="modalType === 'manager'"
            :fundManagers="fundDetail.fund_managers"
            :isExpanded="true"
          />
          <FundAbilityEval
            v-if="modalType === 'ability'"
            :performanceEvaluation="fundDetail.performance_evaluation"
            :isExpanded="true"
          />
          <FundSubscription
            v-if="modalType === 'subscription'"
            :subscriptionRedemption="fundDetail.subscription_redemption"
            :isExpanded="true"
          />
          <FundSameType
            v-if="modalType === 'sametype'"
            :sameTypeFunds="fundDetail.same_type_funds"
            :isExpanded="true"
            @fund-select="handleSameTypeFundSelect"
          />
        </div>
      </div>
    </div>

    <!-- 个股详情弹窗 -->
    <div v-if="stockModalVisible" class="modal-overlay" @click.self="closeStockModal">
      <div class="modal-content stock-modal-content">
        <button type="button" class="modal-close" @click="closeStockModal" aria-label="关闭弹窗">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        </button>
        <div class="modal-body">
          <StockPopup
            :stockData="stockQuoteData"
            :loading="stockQuoteLoading"
            :error="stockQuoteError"
          />
        </div>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="!fundDetail && loading" class="state-box">
      <div class="loading-spinner"></div>
      <p>正在加载基金详情…</p>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="!fundDetail && error" class="state-box is-error">
      <p>{{ error }}</p>
      <button type="button" @click="retry" class="ui-btn ui-btn-primary">重试</button>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!fundDetail && !currentFundCode" class="state-box">
      <p>请输入基金代码或从搜索结果中选择基金</p>
    </div>
  </div>
</template>

<script>
import { ref, watch, computed, onBeforeUnmount } from 'vue'
import FundBasicInfo from './profile/FundBasicInfo.vue'
import FundResearch from './FundResearch.vue'
import FundChart from './performance/FundChart.vue'
import FundRankingTrend from './performance/FundRankingTrend.vue'
import FundAssetAllocation from './holdings/FundAssetAllocation.vue'
import FundScaleChange from './profile/FundScaleChange.vue'
import FundManagerInfo from './profile/FundManagerInfo.vue'
import FundHolderStructure from './holdings/FundHolderStructure.vue'
import FundPortfolio from './holdings/FundPortfolio.vue'
import FundAbilityEval from './performance/FundAbilityEval.vue'
import FundSubscription from './profile/FundSubscription.vue'
import FundSameType from './performance/FundSameType.vue'
import StockPopup from '../../market/components/StockPopup.vue'
import { fundAPI } from '../api'
import { marketAPI } from '../../market/api'

export default {
  name: 'FundDetail',
  emits: ['navigate-to-fund'],
  components: {
    FundBasicInfo,
    FundChart,
    FundResearch,
    FundRankingTrend,
    FundAssetAllocation,
    FundScaleChange,
    FundManagerInfo,
    FundHolderStructure,
    FundPortfolio,
    FundAbilityEval,
    FundSubscription,
    FundSameType,
    StockPopup
  },
  props: {
    fundCode: {
      type: String,
      default: ''
    }
  },
  setup(props, { emit }) {
    const currentFundCode = ref(props.fundCode)
    const fundDetail = ref(null)
    const income = computed(() => {
      const data = fundDetail.value?.money_market
      const rates = new Map((data?.annualized_7d_pct || []).map(r => [r.date, r.value]))
      const values = new Map((data?.income_per_10k || []).map(r => [r.date, r.value]))
      const dates = new Set([...rates.keys(), ...values.keys()])
      return [...dates].sort().reverse().slice(0, 90).map(date => ({
        date,
        value: values.get(date) ?? '—',
        yield: rates.get(date) == null ? '—' : rates.get(date) + '%'
      }))
    })
    const loading = ref(false)
    const error = ref('')
    const modalVisible = ref(false)
    const modalType = ref('')

    const stockModalVisible = ref(false)
    const stockQuoteLoading = ref(false)
    const stockQuoteData = ref(null)
    const stockQuoteError = ref('')

    onBeforeUnmount(() => {
      if (stockModalVisible.value || modalVisible.value) document.body.style.overflow = ''
    })

    const handleStockClick = async (stock) => {
      if (!stock || !stock.code) return
      stockQuoteLoading.value = true
      stockQuoteError.value = ''
      stockQuoteData.value = null
      stockModalVisible.value = true
      document.body.style.overflow = 'hidden'

      try {
        const response = await marketAPI.getStockQuote(stock.code)
        if (response.data?.success && response.data?.data) {
          stockQuoteData.value = response.data.data
        } else {
          stockQuoteError.value = response.data?.error || '获取行情数据失败'
        }
      } catch (err) {
        console.error('获取个股行情失败:', err)
        stockQuoteError.value = err.response?.data?.error || '网络请求失败，请稍后重试'
      } finally {
        stockQuoteLoading.value = false
      }
    }

    const closeStockModal = () => {
      stockModalVisible.value = false
      stockQuoteData.value = null
      stockQuoteLoading.value = false
      stockQuoteError.value = ''
      document.body.style.overflow = ''
    }

    const handleSameTypeFundSelect = (code) => {
      if (!code) return
      closeModal()
      emit('navigate-to-fund', code)
    }

    const riskMetrics = computed(() => fundDetail.value?.risk_metrics ?? null)

    const openModal = (type) => {
      modalType.value = type
      modalVisible.value = true
      document.body.style.overflow = 'hidden'
    }

    const closeModal = () => {
      modalVisible.value = false
      modalType.value = ''
      document.body.style.overflow = ''
    }

    const processedNetWorthTrend = computed(() => {
      if (!fundDetail.value?.net_worth_trend) return []
      try {
        const trend = fundDetail.value.net_worth_trend
        if (Array.isArray(trend) && trend.length > 0) {
          if (trend[0].date && trend[0].net_worth !== undefined) {
            return trend
              .map(item => {
                const ts = new Date(item.date).getTime()
                if (isNaN(ts)) return null
                const val = parseFloat(item.net_worth)
                if (isNaN(val)) return null
                return { x: ts, y: val }
              })
              .filter(item => item !== null)
          }
          if (trend[0].x && trend[0].y !== undefined) {
            return trend
              .filter(item => typeof item.x === 'number' && !isNaN(item.x) && !isNaN(parseFloat(item.y)))
              .map(item => ({ x: item.x, y: parseFloat(item.y) || 0 }))
          }
          if (Array.isArray(trend[0]) && trend[0].length >= 2) {
            return trend
              .filter(item => !isNaN(item[0]) && !isNaN(parseFloat(item[1])))
              .map(item => ({ x: item[0], y: parseFloat(item[1]) || 0 }))
          }
        }
        return []
      } catch (e) {
        console.error('处理净值走势数据错误:', e)
        return []
      }
    })

    const processedAcWorthTrend = computed(() => {
      if (!fundDetail.value?.accumulated_net_worth) return []
      try {
        const trend = fundDetail.value.accumulated_net_worth
        if (Array.isArray(trend) && trend.length > 0) {
          if (trend[0].date !== undefined) {
            return trend
              .filter(item => {
                const ts = new Date(item.date).getTime()
                return !isNaN(ts) && !isNaN(parseFloat(item.position_percentage))
              })
              .map(item => [new Date(item.date).getTime(), parseFloat(item.position_percentage) || 0])
          }
          return trend
            .filter(item => Array.isArray(item) && item.length >= 2 && !isNaN(item[0]) && !isNaN(parseFloat(item[1])))
            .map(item => [item[0], parseFloat(item[1]) || 0])
        }
        return []
      } catch (e) {
        console.error('处理累计净值数据错误:', e)
        return []
      }
    })

    let detailRequest = 0
    const fetchFundDetail = async (code) => {
      const requestId = ++detailRequest
      fundDetail.value = null
      if (!code) {
        loading.value = false
        error.value = ''
        return
      }

      loading.value = true
      error.value = ''
      try {
        const response = await fundAPI.getFundDetail(code)
        if (requestId !== detailRequest) return
        fundDetail.value = response.data
      } catch (err) {
        if (requestId !== detailRequest) return
        console.error('获取基金详情失败:', err)
        error.value = err.response?.data?.error || '获取基金详情失败，请检查基金代码是否正确'
        fundDetail.value = null
      } finally {
        if (requestId === detailRequest) loading.value = false
      }
    }

    const retry = () => {
      if (currentFundCode.value) fetchFundDetail(currentFundCode.value)
    }

    watch(() => props.fundCode, (newCode) => {
      currentFundCode.value = newCode
      fetchFundDetail(newCode)
    }, { immediate: true })

    return {
      currentFundCode,
      fundDetail,
      income,
      loading,
      error,
      processedNetWorthTrend,
      processedAcWorthTrend,
      riskMetrics,
      retry,
      modalVisible,
      modalType,
      openModal,
      closeModal,
      stockModalVisible,
      stockQuoteLoading,
      stockQuoteData,
      stockQuoteError,
      handleStockClick,
      closeStockModal,
      handleSameTypeFundSelect
    }
  }
}
</script>

<style scoped>
.fund-detail {
  width: 100%;
  min-height: 100%;
}

.bento-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
  padding-bottom: 16px;
  align-items: stretch;
}

.span-12 { grid-column: span 12; min-width: 0; }
.span-8 { grid-column: span 8; min-width: 0; }
.span-7 { grid-column: span 7; min-width: 0; }
.span-6 { grid-column: span 6; min-width: 0; }
.span-5 { grid-column: span 5; min-width: 0; }
.span-4 { grid-column: span 4; min-width: 0; }

/* 紧凑均衡的行高比例，消灭空岛 */
.bento-row-1 { height: 500px; }
.bento-row-2 { height: 340px; }
.bento-row-3 { height: 320px; }
.bento-row-4 { height: 332px; }

.income-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.income-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px 12px;
  border-bottom: 1px solid var(--border-subtle);
}

.income-header h3 {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.income-header span {
  font-size: 12px;
  color: var(--text-tertiary);
}

.income-body {
  flex: 1;
  overflow: auto;
  padding: 0 18px 12px;
}

.income-empty {
  padding: 40px 0;
  text-align: center;
  color: var(--text-tertiary);
}

/* 状态卡片 */
.state-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 72px 24px;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  color: var(--text-secondary);
  font-size: 14px;
}

.state-box.is-error {
  border-color: var(--up-border);
  background: var(--up-soft);
  color: var(--up);
}

.loading-spinner {
  width: 28px;
  height: 28px;
  border: 2.5px solid var(--border-default);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* 弹窗 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: var(--bg-overlay);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-content {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  width: min(920px, 92vw);
  height: min(680px, 84vh);
  position: relative;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-modal);
  overflow: hidden;
}

.modal-close {
  position: absolute;
  top: 11px;
  right: 12px;
  width: 28px;
  height: 28px;
  border: 1px solid var(--border-default);
  background: var(--bg-surface);
  color: var(--text-secondary);
  border-radius: var(--radius-sm);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.modal-close:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.modal-body {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.modal-body > * {
  height: 100%;
  border: none;
  box-shadow: none;
  border-radius: 0;
}

.stock-modal-content {
  max-width: 620px;
  height: auto;
  max-height: 85vh;
}

.stock-modal-content .modal-body {
  overflow-y: auto;
}

.stock-modal-content .modal-body > * {
  height: auto;
}

@media (max-width: 1280px) {
  .span-4,
  .span-5,
  .span-7 { grid-column: span 6; }
  .span-8 { grid-column: span 12; }
  .bento-row-1,
  .bento-row-2,
  .bento-row-3,
  .bento-row-4 { height: auto; min-height: 320px; }
}

@media (max-width: 820px) {
  .span-4,
  .span-5,
  .span-6,
  .span-7,
  .span-8,
  .span-12 { grid-column: span 12; }
  .bento-grid { gap: 12px; }
}
</style>
