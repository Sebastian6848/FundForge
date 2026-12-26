<template>
  <div class="fund-detail">
    <!-- 基金基础信息组件 -->
    <FundBasicInfo
      v-if="fundDetail"
      :fundCode="currentFundCode"
      :fundData="fundDetail"
      :riskMetrics="riskMetrics"
    />

    <!-- 主要内容区域 - 12栅格 Bento 玻璃布局 -->
    <div v-if="fundDetail" class="bento-grid">
      <!-- Row 1: 主曲线 (8) + 前十大持仓 (4) -->
      <div class="card span-8 bento-row-1 clickable" @click.stop>
        <FundChart
          :netWorthTrend="processedNetWorthTrend"
          :acWorthTrend="processedAcWorthTrend"
          :grandTotal="fundDetail.total_return_trend"
        />
      </div>
      <div class="card span-4 bento-row-1 clickable" @click="openModal('portfolio')">
        <FundPortfolio
          :portfolio="fundDetail.portfolio"
          @stock-click="handleStockClick"
        />
      </div>

      <!-- Row 2: 同类排名走势 (6) + 基金经理能力 (6) -->
      <div class="card span-6 bento-row-2 clickable" @click="openModal('ranking')">
        <FundRankingTrend
          :rateInSimilarType="fundDetail.ranking_trend"
          :rateInSimilarPercent="fundDetail.ranking_percentage"
        />
      </div>
      <div class="card span-6 bento-row-2 clickable" @click="openModal('manager')">
        <FundManagerInfo
          :fundManagers="fundDetail.fund_managers"
        />
      </div>

      <!-- Row 3: 资产配置 (4) + 持有人结构 (4) + 规模变动 (4) -->
      <div class="card span-4 bento-row-3 clickable" @click="openModal('asset')">
        <FundAssetAllocation
          :assetAllocation="fundDetail.asset_allocation"
        />
      </div>
      <div class="card span-4 bento-row-3 clickable" @click="openModal('holder')">
        <FundHolderStructure
          :holderStructure="fundDetail.holder_structure"
        />
      </div>
      <div class="card span-4 bento-row-3 clickable" @click="openModal('scale')">
        <FundScaleChange
          :fluctuationScale="fundDetail.scale_fluctuation"
        />
      </div>

      <!-- Row 4: 申购赎回 (8) + 能力综合评估 (4) -->
      <div class="card span-8 bento-row-4 clickable" @click="openModal('subscription')">
        <FundSubscription
          :subscriptionRedemption="fundDetail.subscription_redemption"
        />
      </div>
      <div class="card span-4 bento-row-4 clickable" @click="openModal('ability')">
        <FundAbilityEval
          :performanceEvaluation="fundDetail.performance_evaluation"
        />
      </div>

      <!-- Row 5: 同类绩优基金 (12) -->
      <div class="card span-12 bento-row-5 clickable" @click="openModal('sametype')">
        <FundSameType
          :sameTypeFunds="fundDetail.same_type_funds"
          @fund-select="handleSameTypeFundSelect"
        />
      </div>
    </div>

    <!-- 放大模态框 -->
    <div v-if="modalVisible" class="modal-overlay" @click.self="closeModal">
      <div class="modal-content">
        <button class="modal-close" @click="closeModal">×</button>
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
          />
          <FundHolderStructure
            v-if="modalType === 'holder'"
            :holderStructure="fundDetail.holder_structure"
          />
          <FundScaleChange
            v-if="modalType === 'scale'"
            :fluctuationScale="fundDetail.scale_fluctuation"
          />
          <FundPortfolio
            v-if="modalType === 'portfolio'"
            :portfolio="fundDetail.portfolio"
            @stock-click="handleStockClick"
          />
          <FundManagerInfo
            v-if="modalType === 'manager'"
            :fundManagers="fundDetail.fund_managers"
          />
          <FundAbilityEval
            v-if="modalType === 'ability'"
            :performanceEvaluation="fundDetail.performance_evaluation"
          />
          <FundSubscription
            v-if="modalType === 'subscription'"
            :subscriptionRedemption="fundDetail.subscription_redemption"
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
        <button class="modal-close" @click="closeStockModal">×</button>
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
    <div v-else-if="loading" class="loading">
      <div class="loading-spinner"></div>
      <p>正在加载基金详情...</p>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="error">
      <div class="error-icon">⚠️</div>
      <p>{{ error }}</p>
      <button @click="retry" class="retry-btn">重试</button>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!currentFundCode" class="empty-state">
      <div class="empty-icon">📊</div>
      <p>请输入基金代码或从搜索结果中选择基金</p>
    </div>
  </div>
</template>

<script>
import { ref, watch, computed } from 'vue'
import FundBasicInfo from './FundBasicInfo.vue'
import FundChart from './FundChart.vue'
import FundRankingTrend from './FundRankingTrend.vue'
import FundAssetAllocation from './FundAssetAllocation.vue'
import FundScaleChange from './FundScaleChange.vue'
import FundManagerInfo from './FundManagerInfo.vue'
import FundHolderStructure from './FundHolderStructure.vue'
import FundPortfolio from './FundPortfolio.vue'
import FundAbilityEval from './FundAbilityEval.vue'
import FundSubscription from './FundSubscription.vue'
import FundSameType from './FundSameType.vue'
import StockPopup from '../../market/components/StockPopup.vue'
import { fundAPI } from '../api'
import { marketAPI } from '../../market/api'

export default {
  name: 'FundDetail',
  emits: ['navigate-to-fund'],
  components: {
    FundBasicInfo,
    FundChart,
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
    const loading = ref(false)
    const error = ref('')
    const modalVisible = ref(false)
    const modalType = ref('')

    // 个股详情弹窗状态
    const stockModalVisible = ref(false)
    const stockQuoteLoading = ref(false)
    const stockQuoteData = ref(null)
    const stockQuoteError = ref('')

    // 点击持仓股票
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

    // 关闭个股弹窗
    const closeStockModal = () => {
      stockModalVisible.value = false
      stockQuoteData.value = null
      stockQuoteLoading.value = false
      stockQuoteError.value = ''
      document.body.style.overflow = ''
    }

    // 处理同类型基金点击 - 跳转到该基金详情
    const handleSameTypeFundSelect = (fundCode) => {
      if (!fundCode) return
      // 关闭模态框（如果打开的话）
      closeModal()
      // 通知父组件导航到新基金
      emit('navigate-to-fund', fundCode)
    }

    const riskMetrics = computed(() => fundDetail.value?.risk_metrics ?? null)

    // 打开模态框
    const openModal = (type) => {
      modalType.value = type
      modalVisible.value = true
      document.body.style.overflow = 'hidden'
    }

    // 关闭模态框
    const closeModal = () => {
      modalVisible.value = false
      modalType.value = ''
      document.body.style.overflow = ''
    }

    // 处理净值走势数据格式
    const processedNetWorthTrend = computed(() => {
      if (!fundDetail.value?.net_worth_trend) return []

      try {
        // 处理不同的数据格式
        const trend = fundDetail.value.net_worth_trend
        if (Array.isArray(trend) && trend.length > 0) {
          // 新格式: [{date: '2024-01-01', net_worth: 1.23}]
          if (trend[0].date && trend[0].net_worth !== undefined) {
            return trend
              .map(item => {
                const ts = new Date(item.date).getTime()
                if (isNaN(ts)) return null  // skip invalid dates
                const val = parseFloat(item.net_worth)
                if (isNaN(val)) return null  // skip invalid values
                return { x: ts, y: val }
              })
              .filter(item => item !== null)
          }
          // 旧格式1: [{x: timestamp, y: value}]
          if (trend[0].x && trend[0].y !== undefined) {
            return trend
              .filter(item => typeof item.x === 'number' && !isNaN(item.x) && !isNaN(parseFloat(item.y)))
              .map(item => ({
                x: item.x,
                y: parseFloat(item.y) || 0
              }))
          }
          // 旧格式2: [timestamp, value]
          else if (Array.isArray(trend[0]) && trend[0].length >= 2) {
            return trend
              .filter(item => !isNaN(item[0]) && !isNaN(parseFloat(item[1])))
              .map(item => ({
                x: item[0],
                y: parseFloat(item[1]) || 0
              }))
          }
        }
        return []
      } catch (e) {
        console.error('处理净值走势数据错误:', e)
        return []
      }
    })

    // 处理累计净值走势数据
    const processedAcWorthTrend = computed(() => {
      if (!fundDetail.value?.accumulated_net_worth) return []

      try {
        const trend = fundDetail.value.accumulated_net_worth
        if (Array.isArray(trend) && trend.length > 0) {
          // 新格式: [{date: '2024-01-01', position_percentage: 1.23}]
          if (trend[0].date !== undefined) {
            return trend
              .filter(item => {
                const ts = new Date(item.date).getTime()
                return !isNaN(ts) && !isNaN(parseFloat(item.position_percentage))
              })
              .map(item => [
                new Date(item.date).getTime(),
                parseFloat(item.position_percentage) || 0
              ])
          }
          // 旧格式: [[timestamp, value]]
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

    // 获取基金详情
    let detailRequest = 0
    const fetchFundDetail = async (fundCode) => {
      const requestId = ++detailRequest
      fundDetail.value = null
      if (!fundCode) {
        loading.value = false
        error.value = ''
        return
      }

      loading.value = true
      error.value = ''
      try {
        const response = await fundAPI.getFundDetail(fundCode)
        if (requestId !== detailRequest) return
        fundDetail.value = response.data
        console.log('基金详情数据:', response.data)
      } catch (err) {
        if (requestId !== detailRequest) return
        console.error('获取基金详情失败:', err)
        error.value = err.response?.data?.error || '获取基金详情失败，请检查基金代码是否正确'
        fundDetail.value = null
      } finally {
        if (requestId === detailRequest) loading.value = false
      }
    }

    // 重试函数
    const retry = () => {
      if (currentFundCode.value) {
        fetchFundDetail(currentFundCode.value)
      }
    }

    // 监听基金代码变化
    watch(() => props.fundCode, (newCode) => {
      currentFundCode.value = newCode
      fetchFundDetail(newCode)
    }, { immediate: true })

    return {
      currentFundCode,
      fundDetail,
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
  max-width: none;
  margin: 0;
  padding: 0;
  background: transparent;
  min-height: 100%;
}

/* 12 栅格全宽 Bento 玻璃布局 */
.bento-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 18px;
  padding: 0 0 22px;
}

.span-12 { grid-column: span 12; }
.span-8 { grid-column: span 8; }
.span-6 { grid-column: span 6; }
.span-4 { grid-column: span 4; }

.bento-row-1 { height: 500px; display: flex; flex-direction: column; }
.bento-row-2 { height: 470px; display: flex; flex-direction: column; }
.bento-row-3 { height: 440px; display: flex; flex-direction: column; }
.bento-row-4 { height: 470px; display: flex; flex-direction: column; }
.bento-row-5 { min-height: 260px; max-height: 380px; display: flex; flex-direction: column; }

/* 卡片基础样式 - Glisse Liquid Glass */
.card {
  background-color: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-glass);
  overflow: hidden;
  min-width: 0;
}

/* 加载状态 */
.loading {
  text-align: center;
  padding: 64px 20px;
  color: var(--text-secondary);
}

.loading-spinner {
  width: 42px;
  height: 42px;
  border: 3px solid var(--glass-border-subtle);
  border-top-color: var(--accent-navy);
  border-radius: 50%;
  animation: spin 0.9s linear infinite;
  margin: 0 auto 18px;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.loading p {
  font-size: 14px;
  margin-top: 12px;
}

/* 错误状态 */
.error {
  text-align: center;
  padding: 56px 32px;
  color: var(--up-color);
  background: var(--up-bg);
  border: 1px solid var(--up-border);
  backdrop-filter: var(--glass-blur);
  border-radius: var(--radius-lg);
  margin: 16px 0;
}

.error-icon {
  font-size: 52px;
  margin-bottom: 16px;
}

.error p {
  font-size: 15px;
  margin-bottom: 18px;
}

.retry-btn {
  background: var(--accent-navy);
  color: var(--text-inverse);
  border: none;
  padding: 10px 28px;
  border-radius: var(--radius-pill);
  cursor: pointer;
  font-size: 14px;
  font-weight: 600;
  transition: all 0.2s ease;
}

.retry-btn:hover {
  background: var(--accent-navy-hover);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

/* 空状态 */
.empty-state {
  text-align: center;
  padding: 80px 20px;
  color: var(--text-secondary);
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  margin: 16px 0;
}

.empty-icon {
  font-size: 64px;
  margin-bottom: 18px;
  opacity: 0.55;
}

.empty-state p {
  font-size: 15px;
  color: var(--text-tertiary);
}

/* 响应式设计 */
@media (max-width: 1280px) {
  .span-4 { grid-column: span 6; }
  .span-8 { grid-column: span 12; }
  .bento-row-1,
  .bento-row-2,
  .bento-row-3,
  .bento-row-4 { height: auto; min-height: 380px; }
}

@media (max-width: 820px) {
  .span-6,
  .span-4,
  .span-8,
  .span-12 { grid-column: span 12; }
  .bento-grid { gap: 12px; }
}

/* 可点击卡片样式 */
.clickable {
  cursor: pointer;
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
}

.clickable:hover {
  transform: translateY(-2px);
  border-color: var(--glass-border-strong);
  box-shadow: var(--shadow-lg), var(--glass-highlight-inset);
}

/* 模态框样式 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: var(--glass-bg-overlay);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-content {
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  width: 90vw;
  max-width: 900px;
  height: 80vh;
  max-height: 700px;
  position: relative;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-lg);
  animation: modalIn 0.24s ease;
}

@keyframes modalIn {
  from { opacity: 0; transform: scale(0.95); }
  to { opacity: 1; transform: scale(1); }
}

.modal-close {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 34px;
  height: 34px;
  border: 1px solid var(--glass-border-subtle);
  background: var(--glass-bg-subtle);
  color: var(--text-secondary);
  border-radius: var(--radius-pill);
  font-size: 20px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  transition: all 0.18s ease;
}

.modal-close:hover {
  background: var(--glass-bg-hover);
  color: var(--text-primary);
}

.modal-body {
  flex: 1;
  overflow: hidden;
  border-radius: var(--radius-xl);
}

.modal-body > * {
  height: 100%;
}

.stock-modal-content {
  max-width: 620px;
  height: auto;
  max-height: 85vh;
}

.stock-modal-content .modal-body {
  overflow-y: auto;
  overflow-x: hidden;
}

.stock-modal-content .modal-body > * {
  height: auto;
  min-height: 100%;
}
</style>