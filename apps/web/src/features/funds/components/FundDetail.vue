<template>
  <div class="fund-detail">
    <FundBasicInfo
      v-if="fundDetail"
      :fundCode="currentFundCode"
      :fundData="fundDetail"
      :riskMetrics="riskMetrics"
    />

    <div v-if="fundDetail" class="bento-grid">
      <!-- Row 1: 主走势图与重仓持股 -->
      <div class="span-7 bento-row-1">
        <section v-if="fundDetail.money_market" class="income-card ui-card">
          <header class="income-header">
            <h3>货币基金收益</h3>
            <span>近 90 个披露日</span>
          </header>
          <div class="income-body">
            <p v-if="!income.length" class="income-empty">暂无收益数据</p>
            <DetailTable v-else title="货币基金收益" :rows="income" primary="value"
              :columns="[['date','日期'],['value','万份收益 / 元','number'],['yield','七日年化','ratio'],['delta','万份收益变化 / 元','delta']]" />
          </div>
        </section>
        <FundChart
          v-else
          :netWorthTrend="processedNetWorthTrend"
          :reinvested="reinvested"
          :grandTotal="fundDetail.total_return_trend"
        />
      </div>

      <div class="span-5 bento-row-1">
        <FundPortfolio
          :portfolio="selectedPortfolio" :dates="fundDetail.portfolio?.available_dates"
            v-model:report="report" :status="reportStatus"
          :expandable="true"
          @stock-click="handleStockClick"
          @expand="openModal('portfolio', $event)"
        />
      </div>

      <MonthlyPanel v-if="!fundDetail.money_market" class="span-12" :key="currentFundCode"
        :points="monthlyPoints" :basis="monthlyBasis" />

      <!-- Row 2: 档案与费率 / 公募研究 (12) -->
      <div v-if="fundDetail._data_source?.sections" class="span-12">
        <FundResearch :key="currentFundCode" :detail="fundDetail" />
      </div>

      <!-- Row 3: 同类排名 (6) + 基金经理能力 (6) -->
      <div class="span-6 bento-row-2">
        <FundRankingTrend
          :rateInSimilarType="fundDetail.ranking_trend"
          :expandable="true"
          @expand="openModal('ranking', $event)"
        />
      </div>
      <div class="span-6 bento-row-2">
        <FundManagerInfo
          :fundManagers="fundDetail.fund_managers"
          :expandable="true"
          @expand="openModal('manager')"
        />
      </div>

      <!-- Row 4: 资产配置 (4) + 持有人结构 (4) + 股票仓位 (4) -->
      <div class="span-4 bento-row-3">
        <FundAssetAllocation
          :assetAllocation="fundDetail.asset_allocation"
          :expandable="true"
          @expand="openModal('asset', $event)"
        />
      </div>
      <div class="span-4 bento-row-3">
        <FundHolderStructure
          :holderStructure="fundDetail.holder_structure"
          :expandable="true"
          @expand="openModal('holder', $event)"
        />
      </div>
      <div class="span-4 bento-row-3">
        <FundPositionTrend
          :positions="fundDetail.position_trend"
          :fluctuationScale="fundDetail.scale_fluctuation"
          :expandable="true"
          @expand="openModal('position', $event)"
        />
      </div>

      <!-- Row 5: 申购赎回 (7) + 综合诊断 (5，左右结构更饱满) -->
      <div class="span-7 bento-row-4">
        <FundSubscription
          :subscriptionRedemption="fundDetail.subscription_redemption"
          :expandable="true"
          @expand="openModal('subscription', $event)"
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
          :info="fundDetail.basic_info"
          v-model:period="peerPeriod"
          :expandable="true"
          @fund-select="handleSameTypeFundSelect"
          @expand="openModal('sametype')"
        />
      </div>
    </div>

    <!-- 放大模态框 -->
    <div v-if="modalVisible" class="modal-overlay" @click.self="closeModal">
      <div class="modal-content" :class="{ 'peer-modal': modalType === 'sametype' }">
        <button type="button" class="modal-close" @click="closeModal" aria-label="关闭弹窗">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        </button>
        <div class="modal-body">
          <FundRankingTrend
            v-if="modalType === 'ranking'" :initial-view="modalView"
            :rateInSimilarType="fundDetail.ranking_trend"
            :isExpanded="true"
          />
          <FundAssetAllocation
            v-if="modalType === 'asset'" :initial-view="modalView"
            :assetAllocation="fundDetail.asset_allocation"
            :isExpanded="true"
          />
          <FundHolderStructure
            v-if="modalType === 'holder'" :initial-view="modalView"
            :holderStructure="fundDetail.holder_structure"
            :isExpanded="true"
          />
          <FundPositionTrend
            :positions="fundDetail.position_trend"
            v-if="modalType === 'position'" :initial-view="modalView"
            :fluctuationScale="fundDetail.scale_fluctuation"
            :isExpanded="true"
          />
          <FundPortfolio
            v-if="modalType === 'portfolio'" :initial-view="modalView"
            :portfolio="selectedPortfolio" :dates="fundDetail.portfolio?.available_dates"
            v-model:report="report" :status="reportStatus"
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
            v-if="modalType === 'subscription'" :initial-view="modalView"
            :subscriptionRedemption="fundDetail.subscription_redemption"
            :isExpanded="true"
          />
          <FundSameType
            v-if="modalType === 'sametype'"
            :info="fundDetail.basic_info"
            v-model:period="peerPeriod"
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
import DetailTable from '../../../shared/tables/DetailTable.vue'
import { ref, watch, computed, onBeforeUnmount } from 'vue'
import FundBasicInfo from './profile/FundBasicInfo.vue'
import FundResearch from './FundResearch.vue'
import MonthlyPanel from '../../../shared/performance/MonthlyPanel.vue'
import { tradingDate } from '../../../shared/dates'
import FundChart from './performance/FundChart.vue'
import FundRankingTrend from './performance/FundRankingTrend.vue'
import FundAssetAllocation from './holdings/FundAssetAllocation.vue'
import FundPositionTrend from './holdings/FundPositionTrend.vue'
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
    DetailTable,
    FundBasicInfo,
    FundChart,
    MonthlyPanel,
    FundResearch,
    FundRankingTrend,
    FundAssetAllocation,
    FundPositionTrend,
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
    const peerPeriod = ref('1m')
    const currentFundCode = ref(props.fundCode)
    const fundDetail = ref(null)
    const income = computed(() => {
      const data = fundDetail.value?.money_market
      const rates = new Map((data?.annualized_7d_pct || []).map(r => [r.date, r.value]))
      const values = new Map((data?.income_per_10k || []).map(r => [r.date, r.value]))
      const dates = new Set([...rates.keys(), ...values.keys()])
      const sorted = [...dates].sort()
      return sorted.map((date,i) => {
        const value = values.get(date), previous = values.get(sorted[i-1])
        return {date, value, yield:rates.get(date), delta: value != null && previous != null ? value-previous : null}
      }).slice(-90)
    })
    const loading = ref(false)
    const error = ref('')
    const modalVisible = ref(false)
    const modalType = ref('')
    const modalView = ref('')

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

    const openModal = (type, view) => {
      modalView.value = view || ''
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

    const report = ref('')
    const selectedPortfolio = ref(null)
    const reportStatus = ref('')
    watch(fundDetail, detail => { report.value = detail?.portfolio?.report_date || '' })
    watch([report, fundDetail], async ([date, detail], _, cleanup) => {
      selectedPortfolio.value = null
      reportStatus.value = ''
      if (!detail || !date || date === detail.portfolio?.report_date) {
        selectedPortfolio.value = detail?.portfolio
        return
      }
      const controller = new AbortController()
      cleanup(() => controller.abort())
      reportStatus.value = '正在获取历史持仓…'
      try {
        const { data } = await fundAPI.getHoldings(currentFundCode.value, date, controller.signal)
        if (controller.signal.aborted) return
        if (data.report_date !== date) throw new Error('报告期不匹配')
        selectedPortfolio.value = data
        reportStatus.value = ''
      } catch {
        if (!controller.signal.aborted) reportStatus.value = '该报告期暂无持仓，请切换日期'
      }
    }, { immediate: true })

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
      peerPeriod,
      currentFundCode,
      fundDetail,
      income,
      loading,
      error,
      processedNetWorthTrend, report, selectedPortfolio, reportStatus,
      reinvested: computed(() => (fundDetail.value?.net_worth_trend || [])
        .filter(row => row.reinvested_nav > 0).map(row => ({ x: Date.parse(row.date), y: row.reinvested_nav }))),
      monthlyPoints: computed(() => processedNetWorthTrend.value
        .filter(({ x }) => Number.isFinite(new Date(x).getTime()))
        .map(({ x, y }) => ({ date: tradingDate(new Date(x)), value: y }))),
      monthlyBasis: computed(() => {
        const origin = fundDetail.value?._data_source?.sections?.net_worth_trend
        const label = { eastmoney: '东方财富', ths: '同花顺' }[origin] || origin
        return [label, '单位净值变动（未计分红再投，拆分会影响数值）'].filter(Boolean).join(' · ')
      }),
      riskMetrics,
      retry,
      modalVisible,
      modalType, modalView,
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

.modal-content.peer-modal { width: min(1380px, 96vw); }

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
  .bento-row-1 { grid-column: span 12; }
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
