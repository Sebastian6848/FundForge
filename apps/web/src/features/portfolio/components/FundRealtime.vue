<template>
  <div class="realtime-container">
    <div class="top-row">
      <button class="btn btn-primary add-fund-trigger" @click="$emit('add')">
        + 添加基金
      </button>
      <button class="btn btn-blue" @click="openAddFundModal">仅跟踪</button>
      <button class="btn btn-blue" @click="$emit('refresh'); refreshAll()" :disabled="refreshing || funds.length === 0">
        {{ refreshing ? '刷新中...' : '刷新估值' }}
      </button>
      <div class="sort-box">
        <select v-model="sortBy" class="select-sort">
          <option value="changeDesc">收益率从高到低</option>
          <option value="todayProfitDesc">今日盈亏从高到低</option>
          <option value="todayProfitAsc">今日盈亏从低到高</option>
          <option value="totalProfitDesc">持有收益从高到低</option>
        </select>
      </div>
      <button v-if="hasLegacy" class="btn btn-blue" @click="importLegacy">导入旧基金持仓</button>
      <button class="btn btn-blue" @click="exportData">导出数据</button>
      <label class="btn btn-green" for="import-file">导入数据</label>
      <input id="import-file" class="hidden-file" type="file" accept="application/json" @change="importData" />
    </div>

    <p v-if="missingPrice" role="status">部分持仓尚无净值，暂不显示汇总收益。{{ refreshing ? '正在更新…' : '请刷新估值。' }}</p>
    <!-- Overview Box -->
    <div class="overview-box">
      <div class="overview-head">
        <div class="title-with-icon">基金持仓<span v-if="activeTab.startsWith('group_')" class="scope-tag">{{ portfolioGroups.find(g => 'group_' + g.id === activeTab)?.name || '' }}</span><span v-else-if="activeTab==='rebalance'" class="scope-tag">再平衡</span><span v-else-if="activeTab==='dividend'" class="scope-tag">红利低波</span></div>
        <div class="meta-info">持仓收益率 =（当前市值 − 持仓成本）÷ 持仓成本 · 更新于 {{ nowTime }}</div>
      </div>
      <div class="overview-grid" v-if="hasHoldings && !missingPrice">
        <div class="overview-cell purple">
          <div class="cell-label">总市值</div>
          <div class="cell-val">¥{{ formatMoney(totalAsset) }}</div>
        </div>
        <div class="overview-cell">
          <div class="cell-label">总成本</div>
          <div class="cell-val">¥{{ totalCost.toFixed(2) }}</div>
        </div>
        <div class="overview-cell">
          <div class="cell-label">总收益</div>
          <div class="cell-val" :class="profitTotalClass">{{ totalProfitTotal >= 0 ? '+' : '' }}¥{{ formatMoney(totalProfitTotal) }}</div>
        </div>
        <div class="overview-cell">
          <div class="cell-label">持仓收益率</div>
          <div class="cell-val" :class="profitTotalClass">{{ totalCost ? formatChange(totalReturnRate) : '—' }}</div>
        </div>
        <div class="overview-cell">
          <div class="cell-label">今日盈亏</div>
          <div class="cell-val" :class="profitTodayClass">{{ dailyPending ? '待更新' : signedMoney(totalProfitToday) }}</div>
        </div>
        <div class="overview-cell">
          <div class="cell-label">今日涨跌幅</div>
          <div class="cell-val" :class="profitTodayClass">{{ dailyPending ? '待更新' : formatChange(todayReturnRate) }}</div>
        </div>
      </div>
      <div v-else class="overview-grid empty-hint">{{ missingPrice ? '等待净值' : '暂未设置持仓' }}</div>
    </div>

    <!-- 挂起交易提示 -->
    <div class="pending-txns-bar" v-if="pendingTxns.length">
      <div class="pending-header" @click="showPending = !showPending">
        <span>⏳ {{ pendingTxns.length }} 笔交易待结算（等待当日净值公布）</span>
        <span class="pending-toggle">{{ showPending ? '收起 ▲' : '展开 ▼' }}</span>
      </div>
      <div class="pending-list" v-if="showPending">
        <div class="pending-item" v-for="txn in pendingTxns" :key="txn.id">
          <span class="p-type" :class="txn.type">{{ txn.type === 'buy' ? '买入' : '卖出' }}</span>
          <span class="p-name">{{ txn.fundName }}</span>
          <span class="p-val">{{ txn.type === 'buy' ? '¥' + txn.inputValue.toFixed(2) : formatShare(txn.inputValue) + ' 份' }}</span>
          <span class="p-date">交易日 {{ txn.tradeDate }}</span>
          <button class="btn-cancel-txn" :disabled="settling === txn.id" @click="cancelPendingTxn(txn.id)">取消</button>
        </div>
      </div>
    </div>

    <!-- Tabs -->
    <div class="content-tabs">
      <div class="ctab" :class="{active: activeTab==='all'}" @click="activeTab='all'">
        全部基金
      </div>
      <div
        v-for="g in portfolioGroups"
        :key="g.id"
        class="ctab"
        :class="{active: activeTab === 'group_' + g.id}"
        @click="activeTab = 'group_' + g.id"
        @contextmenu.prevent="openGroupContextMenu($event, g.id)"
      >
        {{ g.name }}
      </div>
      <button class="ctab btn-add-group" @click="openAddGroupModal" title="新建分组">＋ 新建分组</button>
      <div v-if="hasRebalanceFunds" class="ctab" :class="{active: activeTab==='rebalance'}" @click="activeTab='rebalance'">再平衡管理</div>
      <label v-if="activeTab === 'rebalance'" class="threshold-label" @click.stop>
        ≥<input v-model.number="rebalanceThreshold" type="number" min="1" step="1" class="threshold-input" />%
      </label>
      <div v-if="hasDividendFunds" class="ctab" :class="{active: activeTab==='dividend'}" @click="activeTab='dividend'">📉 红利低波</div>
    </div>

    <!-- Context menu for group tabs -->
    <div
      v-if="contextMenu.show"
      class="context-menu"
      :style="{left: contextMenu.x + 'px', top: contextMenu.y + 'px'}"
      @click.stop
    >
      <div class="context-menu-item" @click="renameGroupFromMenu">✏️ 重命名</div>
      <div class="context-menu-item danger" @click="deleteGroupFromMenu">🗑️ 删除分组</div>
    </div>

    <!-- Card Grid -->
    <div class="fund-grid" v-if="displayFunds.length">
      <div
        v-for="(fund, index) in displayFunds"
        :key="fund.code"
        class="fund-item-card"
        :class="{ dragging: dragIndex === index }"
        :draggable="activeTab === 'all'"
        @dragstart="activeTab === 'all' && onDragStart($event, index)"
        @dragend="onDragEnd"
        @dragover="onDragOver($event, index)"
      >
        <div class="card-head">
          <button class="c-title detail-link" @click.stop="openFundDetail(fund)" title="查看基金详情">{{ fund.name }}</button>
          <button v-if="!holdings[fund.code]" class="btn-del" @click.stop="removeFund(fund.code)">删除</button>
        </div>
        <div class="c-tags">
          <span class="tag code-tag">{{ fund.code }}</span>
          <span class="tag red" v-if="holdings[fund.code]">持仓</span>
          <span class="tag pink">场外</span>
          <div class="group-assign-wrapper" @click.stop>
            <select
              class="group-assign-select"
              :value="fundGroupMap[fund.code] || ''"
              @change="assignFundToGroup(fund.code, $event.target.value || null)"
            >
              <option value="">未分组</option>
              <option v-for="g in portfolioGroups" :key="g.id" :value="g.id">{{ g.name }}</option>
            </select>
          </div>
        </div>
        <div v-if="!getCurrentPrice(fund)" class="c-hero">暂无公布净值</div>
        <template v-else>
        <div class="c-hero">
          <div class="hero-metric">
            <div class="hero-chip" :class="getChangeClass(fund.gszzl)">{{ fund.gszzl == null ? '待更新' : formatChange(fund.gszzl) }}</div>
            <div class="hero-label">{{ getPriceStatusLabel(fund) }}涨跌</div>
            <div class="hero-sub">单位净值 {{ formatPrice(fund.dwjz) }}</div>
          </div>
          <div class="hero-metric" v-if="holdings[fund.code]">
            <div class="hero-chip" :class="getHoldingProfitTodayClass(fund)">
              {{ signedMoney(getHoldingProfitToday(fund)) }}
            </div>
            <div class="hero-label">{{ getPriceStatusLabel(fund) }}盈亏</div>
            <div class="hero-sub">{{ hasFreshEstimate(fund) ? '估算值' : '最新净值' }} {{ formatGsz(fund) }}</div>
          </div>
        </div>

        <div class="c-holdings-area">
          <div class="c-h-head">
            <span class="c-h-title">
              持仓信息
              <button class="c-h-pen" @click.stop="openTradeHistory(fund)">交易 {{ getFundTradeRecords(fund).length }} 笔</button>
            </span>
            <div class="c-h-actions">
              <button class="btn-sm b-trade" @click.stop="openTradeModal(fund, 'buy')">买卖</button>
              <button v-if="holdings[fund.code]" class="btn-sm b-edit" @click.stop="openEditModal(fund)">修改</button>
            </div>
          </div>
          <div class="c-h-grid" v-if="holdings[fund.code]">
            <div class="grid-box">
              <div class="g-label">持有份额</div>
              <div class="g-val">{{ formatShare(holdings[fund.code].share) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">平均成本</div>
              <div class="g-val">{{ formatPrice(holdings[fund.code].cost) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">当前市值</div>
              <div class="g-val">¥{{ formatMoney(getHoldingEstimatedAmount(fund)) }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label" title="按最新公布净值计算">公布市值</div>
              <div class="g-val">{{ fund.dwjz ? '¥' + formatMoney(getHoldingAmount(fund)) : '—' }}</div>
            </div>
            <div class="grid-box">
              <div class="g-label">收益金额</div>
              <div class="g-val" :class="getHoldingProfitTotalClass(fund)">
                {{ getHoldingProfitTotal(fund) >= 0 ? '+' : '' }}¥{{ formatMoney(getHoldingProfitTotal(fund)) }}
              </div>
            </div>
            <div class="grid-box">
              <div class="g-label">持仓收益率</div>
              <div class="g-val" :class="getHoldingProfitTotalClass(fund)">
                {{ holdings[fund.code].cost ? formatChange(getHoldingReturnRate(fund)) : '—' }}
              </div>
            </div>
          </div>
          <div class="c-h-grid empty" v-else>
            <button class="btn-sm b-trade" @click.stop="openEditModal(fund)">录入持仓</button>
          </div>
        </div>

        </template>
        <FundTrend :fund="fund" />
        <div class="c-time">
          更新时间: {{ fund.gztime || '-' }} | 净值日期: {{ fund.jzrq || '-' }}
        </div>
      </div>
    </div>
    <div v-else class="portfolio-empty">
      <div class="portfolio-empty-icon">📌</div>
      <div class="portfolio-empty-title">{{ emptyTitle }}</div>
      <div class="portfolio-empty-hint">{{ emptyHint }}</div>
      <button class="btn btn-primary" @click="$emit('add')">+ 添加基金</button>
    </div>

    <div v-if="addFundModalOpen" class="modal-overlay" @click.self="closeAddFundModal">
      <div class="modal-box add-fund-modal">
        <div class="modal-title-row">
          <h3>跟踪基金（不录入持仓）</h3>
          <button class="modal-close" @click="closeAddFundModal" aria-label="关闭">×</button>
        </div>

        <div class="add-search-box">
          <input
            v-model="searchTerm"
            @input="handleSearchInput"
            @keyup.enter="confirmAddFund"
            placeholder="输入基金名称或代码"
            class="modal-input add-search-input"
            autofocus
          />
        </div>

        <div v-if="searchLoading" class="add-loading">搜索中...</div>
        <div v-else-if="searchResults.length > 0" class="add-result-list">
          <button
            v-for="fund in searchResults"
            :key="fund.CODE"
            class="add-result-item"
            :class="{ selected: isSelected(fund.CODE) }"
            @click="selectFundForAdd(fund)"
          >
            <span class="fund-code">{{ fund.CODE }}</span>
            <span class="fund-name">{{ fund.NAME }}</span>
          </button>
        </div>
        <div v-else-if="searchTerm" class="add-empty">未找到匹配基金</div>
        <div v-else class="add-empty">输入基金名称、简称或 6 位代码后选择基金</div>

        <div class="modal-actions">
          <button class="btn" @click="closeAddFundModal">取消</button>
          <button class="btn btn-primary" @click="confirmAddFund" :disabled="refreshing || (!selectedFunds.length && !searchTerm)">
            确定添加
          </button>
        </div>
      </div>
    </div>

    <div v-if="holdingModal.open" class="modal-overlay" @click.self="closeHoldingModal">
      <div class="modal-box holding-modal">
        <div class="modal-title-row holding-title-row">
          <div>
            <div class="modal-kicker">买卖交易</div>
            <h3>{{ holdingModal.fund?.name }} <span class="fund-code-sm">#{{ holdingModal.fund?.code }}</span></h3>
          </div>
          <button class="modal-close" @click="closeHoldingModal" aria-label="关闭">×</button>
        </div>

        <div class="fund-modal-info holding-summary-card">
          <div class="fund-nav-info">
            <div>
              <span class="nav-label">上一交易日净值</span>
              <span class="nav-value">{{ formatPrice(holdingModal.fund?.dwjz) }}</span>
            </div>
            <span class="nav-date" v-if="holdingModal.fund?.jzrq">{{ holdingModal.fund.jzrq }}</span>
          </div>
        </div>

        <div class="elegant-trade-box">
          <div class="trade-toggle">
            <div
              class="trade-toggle-btn buy"
              :class="{ active: tradeForm.type === 'buy' }"
              @click="tradeForm.type = 'buy'"
            >
              加仓买入
            </div>
            <div
              class="trade-toggle-btn sell"
              :class="{ active: tradeForm.type === 'sell' }"
              @click="tradeForm.type = 'sell'"
            >
              减仓卖出
            </div>
          </div>

          <div class="form-group elegant-input-group">
            <label>交易日期</label>
            <div class="input-wrapper date-wrapper">
              <input v-model="tradeForm.tradeDate" type="date" class="modal-input no-border" :max="todayDate" />
            </div>
          </div>

          <div class="trade-nav-derived" v-if="getTradeNav() > 0">
            <span>参考净值：¥{{ formatPrice(getTradeNav()) }}</span>
            <span class="nav-date-hint" v-if="tradeForm.tradeDate && tradeForm.tradeDate < todayDate && !getTradeNav()">该日无公布净值，请核对交易日</span>
            <span class="nav-date-hint" v-else-if="tradeForm.tradeDate === todayDate && !hasExactNavForDate(holdingModal.fund, todayDate)">⚠️ 当日净值未公布，交易将挂起</span>
            <span class="nav-date-hint confirmed" v-else-if="tradeForm.tradeDate === todayDate && hasExactNavForDate(holdingModal.fund, todayDate)">✓ 当日净值已公布</span>
          </div>

          <div class="form-group elegant-input-group">
            <label>{{ tradeForm.type === 'buy' ? '加仓金额' : '减仓份额' }}</label>
            <div class="input-wrapper">
              <span class="prefix">{{ tradeForm.type === 'buy' ? '¥' : '📦' }}</span>
              <input
                v-model.number="tradeForm.inputValue"
                type="number"
                step="any"
                :placeholder="tradeForm.type === 'buy' ? '请输入加仓金额' : '请输入减仓份额'"
                class="modal-input no-border highlight"
              />
            </div>
            <div class="trade-inline-hint" v-if="tradeForm.inputValue && getTradeNav() > 0">
              <template v-if="tradeForm.type === 'buy'">
                <span>折算份额 {{ formatShare(tradeForm.inputValue / getTradeNav()) }} 份</span>
                <span>交易后总份额 {{ formatShare(getTradeResultShares()) }} 份</span>
              </template>
              <template v-else>
                <span>预计到账 ¥{{ (tradeForm.inputValue * getTradeNav()).toFixed(2) }}</span>
                <span>交易后剩余份额 {{ formatShare(getTradeResultShares()) }} 份</span>
                <span class="warning" v-if="getTradeResultShares() < 0">份额不足</span>
              </template>
            </div>
          </div>

          <div class="modal-actions elegant-actions">
            <button class="elegant-btn-cancel" @click="closeHoldingModal">取消</button>
            <button
              class="elegant-btn-confirm"
              :class="tradeForm.type"
              @click="saveTrade"
              :disabled="!canSubmitTrade()"
            >
              {{ submitButtonText() }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="tradeHistoryModal.open" class="modal-overlay" @click.self="closeTradeHistory">
      <div class="modal-box holding-modal trade-history-modal">
        <div class="modal-title-row holding-title-row">
          <div>
            <div class="modal-kicker">买卖记录</div>
            <h3>{{ tradeHistoryModal.fund?.name }} <span class="fund-code-sm">#{{ tradeHistoryModal.fund?.code }}</span></h3>
          </div>
          <button class="modal-close" @click="closeTradeHistory" aria-label="关闭">×</button>
        </div>

        <div class="trade-history-table" v-if="getFundTradeRecords(tradeHistoryModal.fund).length">
          <div class="trade-history-row trade-history-head">
            <span>类型</span>
            <span>时间</span>
            <span>金额</span>
            <span>份额</span>
            <span>状态</span>
          </div>
          <div
            class="trade-history-row"
            v-for="record in getFundTradeRecords(tradeHistoryModal.fund)"
            :key="record.id"
          >
            <span class="trade-type" :class="record.type">{{ record.type === 'buy' ? '买' : '卖' }}</span>
            <span>{{ record.tradeDate || '-' }}</span>
            <span>¥{{ formatMoney(record.amount) }}</span>
            <span>{{ formatShare(record.share) }}</span>
            <span class="trade-status" :class="record.status">{{ getTradeStatusText(record.status) }}</span>
          </div>
        </div>
        <div class="trade-history-empty" v-else>暂无买卖记录</div>
      </div>
    </div>

    <!-- Group management modal -->
    <div v-if="showGroupModal" class="modal-overlay" @click.self="closeGroupModal">
      <div class="modal-box group-modal">
        <div class="modal-title-row">
          <h3>{{ editingGroup ? '重命名分组' : '新建分组' }}</h3>
          <button class="modal-close" @click="closeGroupModal" aria-label="关闭">×</button>
        </div>
        <input
          v-model="groupName"
          type="text"
          placeholder="请输入分组名称"
          class="modal-input group-name-input"
          @keyup.enter="saveGroup"
          autofocus
        />
        <div class="modal-actions">
          <button class="btn" @click="closeGroupModal">取消</button>
          <button class="btn btn-primary" @click="saveGroup" :disabled="!groupName.trim()">
            {{ editingGroup ? '保存' : '创建' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Standalone set/edit holding modal -->
    <div v-if="showEditModal" class="modal-overlay" @click.self="closeEditModal">
      <div class="modal-box holding-modal">
        <div class="modal-title-row holding-title-row">
          <div>
            <div class="modal-kicker">{{ holdings[editForm.fund?.code] ? '修改持仓' : '设置持仓' }}</div>
            <h3>{{ editForm.fund?.name }} <span class="fund-code-sm">#{{ editForm.fund?.code }}</span></h3>
          </div>
          <button class="modal-close" @click="closeEditModal" aria-label="关闭">×</button>
        </div>

        <div class="set-holding-form">
          <div class="form-group elegant-input-group">
            <label>按公布净值的持有金额 (元)</label>
            <div class="input-wrapper">
              <span class="prefix">¥</span>
              <input v-model.number="editForm.amount" type="number" step="any" placeholder="请输入当前持有金额" class="modal-input no-border highlight" />
            </div>
          </div>
          <div class="form-group elegant-input-group">
            <label>按公布净值的持有收益 (元)</label>
            <div class="input-wrapper">
              <span class="prefix">¥</span>
              <input v-model.number="editForm.profit" type="number" step="any" placeholder="0" class="modal-input no-border" />
            </div>
          </div>
          <div class="form-group elegant-input-group" v-if="editForm.fund">
            <label class="hint-label">份额按最新公布净值 ¥{{ formatPrice(editForm.fund.dwjz) }} 自动计算</label>
          </div>
          <div class="modal-actions elegant-actions">
            <button class="elegant-btn-cancel" @click="closeEditModal">取消</button>
            <button class="elegant-btn-confirm buy" @click="saveEdit" :disabled="!editForm.amount">保存修改</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { tradingDate } from '../../../shared/dates.js'
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { loadFundHistory, loadFundQuote } from '../api'
import { formatPrice, formatUnits as formatShare, calculatePosition, fundPositions, holdingReturn } from '../positions'
import FundTrend from './realtime/FundTrend.vue'
import { useFundGroups } from './realtime/useFundGroups'
import { useFundSearch } from './realtime/useFundSearch'
import { useLedgerBackup } from './realtime/useLedgerBackup'
import { useTrades } from './realtime/useTrades'
import {
  hasFreshEstimate, getCurrentPrice, getLatestPublishedPrice, applyFundQuote,
  hasExactNavForDate
} from './realtime/quotes'

const props = defineProps({ positions: Array, transactions: Array, write: Function, book: { type: Object, required: true }, saveBook: { type: Function, required: true } })
const emit = defineEmits(['view-detail', 'add', 'refresh'])
const prefix = 'ledger:' + props.book.id + ':'
const storage = {
  getItem: key => localStorage.getItem(prefix + key),
  setItem: (key, value) => localStorage.setItem(prefix + key, value)
}
let disposed = false
const funds = ref([])
const holdings = ref({})  // { code: { share, cost } }
const refreshing = ref(false)
const refreshMs = ref(60000)
const nowTime = ref('--:--')
const sortBy = ref('changeDesc')
const activeTab = ref('all')
const refreshTimer = ref(null)
const timeTimer = ref(null)
// 再平衡阈值（百分比）
const rebalanceThreshold = ref(8)

// 独立修改弹窗
const showEditModal = ref(false)
const editForm = ref({ fund: null, amount: '', profit: 0 })
const write = (action, entries, positions) => !disposed && props.write(props.book, action, entries, positions)
watch(() => props.book.positions, rows => {
  holdings.value = Object.fromEntries(rows.filter(p => p.kind === 'fund').map(p => [p.code, { share: p.units, cost: p.cost }]))
}, { immediate: true })
const commit = async (next, list = funds.value, action, entries) => {
  if (disposed) return false
  const positions = fundPositions(props.book, next, list)
  if (action) return write(action, entries, positions)
  if (!await props.saveBook({ ...props.book, positions })) return false
  holdings.value = next
  return true
}
// 通过后端接口获取基金数据
const positionMap = computed(() => new Map(
  (props.positions || []).filter(row => row.kind === 'fund').map(row => [row.code, row])
))
const quotedFunds = computed(() => funds.value.map(fund => holdings.value[fund.code]
  ? applyFundQuote(fund, positionMap.value.get(fund.code)?.fund_quote)
  : fund))

const fetchFundData = async (code, name) => {
  const existing = funds.value.find(f => f.code === code)
  const latest = existing?.netWorthTrend?.at(-1)?.date
  const [history, quote] = await Promise.all([
    latest === tradingDate() ? existing.netWorthTrend : loadFundHistory(code).catch(() => null),
    holdings.value[code] ? null : loadFundQuote(code)
  ])
  return applyFundQuote({
    code,
    name: name || existing?.name || code,
    netWorthTrend: history || existing?.netWorthTrend || []
  }, quote)
}

const {
  todayDate, holdingModal, tradeForm, pendingTxns, tradeRecords, tradeHistoryModal, showPending,
  getFundTradeRecords, getTradeStatusText, openTradeModal, openTradeHistory, closeTradeHistory,
  closeHoldingModal, getTradeNav, getTradeResultShares, canSubmitTrade, submitButtonText,
  saveTrade, cancelPendingTxn, settlePendingTxnsIfReady, settling
} = useTrades(props, quotedFunds, holdings, write)

const metricBySort = (fund, key) => {
  if (key === 'todayProfitDesc' || key === 'todayProfitAsc') return getHoldingProfitToday(fund)
  if (key === 'totalProfitDesc') return getHoldingProfitTotal(fund)
  return typeof fund.gszzl === 'number' ? fund.gszzl : parseFloat(fund.gszzl) || 0
}

const sortedFunds = computed(() => {
  const orderMap = {}
  fundOrder.value.forEach((code, i) => { orderMap[code] = i })
  funds.value.forEach(f => { if (!(f.code in orderMap)) orderMap[f.code] = Infinity })

  const list = [...quotedFunds.value]
  list.sort((a, b) => {
    const orderDiff = orderMap[a.code] - orderMap[b.code]
    if (orderDiff !== 0) return orderDiff
    const aVal = metricBySort(a, sortBy.value)
    const bVal = metricBySort(b, sortBy.value)
    if (sortBy.value === 'todayProfitAsc') return aVal - bVal
    return bVal - aVal
  })
  return list
})

const displayFunds = computed(() => {
  if (activeTab.value === 'all') return sortedFunds.value
  if (activeTab.value.startsWith('group_')) {
    const groupId = activeTab.value.replace('group_', '')
    return sortedFunds.value.filter(f => fundGroupMap.value[f.code] === groupId)
  }
  if (activeTab.value === 'rebalance') {
    return sortedFunds.value.filter(f => {
      const h = holdings.value[f.code]
      if (!h || !h.share) return false
      const amount = getHoldingEstimatedAmount(f)
      if (!amount) return false
      const diffRatio = Math.abs(getHoldingProfitTotal(f) / amount)
      return diffRatio >= rebalanceThreshold.value / 100
    })
  }
  if (activeTab.value === 'dividend') {
    return sortedFunds.value.filter(f => /红利|低波|价值|股息|高股息/.test(f.name || ''))
  }
  return sortedFunds.value
})

const emptyTitle = computed(() => {
  if (activeTab.value.startsWith('group_')) {
    const g = portfolioGroups.value.find(g => 'group_' + g.id === activeTab.value)
    return g ? `”${g.name}” 分组暂无基金` : '暂无基金'
  }
  if (activeTab.value === 'rebalance') return '暂无需要再平衡的基金'
  if (activeTab.value === 'dividend') return '暂无匹配”红利低波”主题的基金'
  return '暂无基金'
})

const emptyHint = computed(() => {
  if (activeTab.value.startsWith('group_')) return '将基金分配到该分组即可在此查看'
  if (activeTab.value === 'rebalance') return `当前持仓波动处于 ±${rebalanceThreshold.value}% 以内`
  if (activeTab.value === 'dividend') return '请添加名称包含”红利 / 低波 / 股息”等关键词基金'
  return '点击添加基金后，搜索基金名称或代码即可加入持仓列表'
})

const {
  dragIndex, dragOverIndex, fundOrder, onDragStart, onDragOver, onDragEnd,
  portfolioGroups, fundGroupMap, showGroupModal, editingGroup, groupName, contextMenu,
  openAddGroupModal, closeGroupModal, saveGroup, assignFundToGroup,
  openGroupContextMenu, closeContextMenu, renameGroupFromMenu, deleteGroupFromMenu
} = useFundGroups(storage, activeTab, displayFunds)

const {
  searchTerm, searchResults, selectedFunds, searchLoading, addFundModalOpen,
  openAddFundModal, closeAddFundModal, isSelected, selectFundForAdd, handleSearchInput, confirmAddFund
} = useFundSearch(storage, funds, activeTab, refreshing, fundOrder, fetchFundData)

const missingPrice = computed(() => displayFunds.value.some(f => holdings.value[f.code] && !getCurrentPrice(f)))
const hasHoldings = computed(() => {
  return displayFunds.value.some(f => holdings.value[f.code] && holdings.value[f.code].share)
})

const hasRebalanceFunds = computed(() => {
  return quotedFunds.value.some(f => {
    const h = holdings.value[f.code]
    if (!h || !h.share) return false
    const amount = getHoldingEstimatedAmount(f)
    if (!amount) return false
    return Math.abs(getHoldingProfitTotal(f) / amount) >= rebalanceThreshold.value / 100
  })
})

const hasDividendFunds = computed(() => {
  return funds.value.some(f => /红利|低波|价值|股息|高股息/.test(f.name || ''))
})

const totalFor = metric => computed(() => displayFunds.value.reduce((sum, fund) =>
  holdings.value[fund.code]?.share ? sum + metric(fund) : sum, 0))
const totalAsset = totalFor(fund => getHoldingEstimatedAmount(fund))
const totalProfitToday = totalFor(fund => getHoldingProfitToday(fund))
const dailyPending = computed(() => displayFunds.value.some(fund =>
  holdings.value[fund.code] && getHoldingProfitToday(fund) == null))
const previousValue = fund =>
  holdings.value[fund.code].share * (positionMap.value.get(fund.code)?.fund_quote?.previous_nav || 0)
const totalPreviousAsset = totalFor(previousValue)
const weightedChange = totalFor(fund => previousValue(fund) * fund.gszzl)
const totalProfitTotal = totalFor(fund => getHoldingProfitTotal(fund))
const totalCost = totalFor(fund => getHoldingCostAmount(fund))
const totalReturnRate = computed(() => holdingReturn(totalProfitTotal.value, totalCost.value))

const todayReturnRate = computed(() => {
  if (!totalPreviousAsset.value) return 0
  return weightedChange.value / totalPreviousAsset.value
})

const getValueClass = (val) => {
  const num = typeof val === 'number' ? val : parseFloat(val)
  if (!Number.isFinite(num)) return ''
  return num > 0 ? 'up' : num < 0 ? 'down' : 'flat'
}

const signedMoney = value => value == null ? '待更新' : (value >= 0 ? '+' : '') + '¥' + formatMoney(value)
const profitTodayClass = computed(() => dailyPending.value ? '' : getValueClass(totalProfitToday.value))
const profitTotalClass = computed(() => getValueClass(totalProfitTotal.value))

// ==================== 方法 ====================
const getChangeClass = (val) => {
  const num = typeof val === 'number' ? val : parseFloat(val)
  if (!Number.isFinite(num)) return ''
  return getValueClass(num)
}

const formatGsz = (fund) => {
  const price = getCurrentPrice(fund)
  return price ? formatPrice(price) : '—'
}

const formatChange = (val) => {
  const num = typeof val === 'number' ? val : parseFloat(val)
  if (isNaN(num)) return '-'
  return (num >= 0 ? '+' : '') + num.toFixed(2) + '%'
}
const getPriceStatusLabel = (fund) => hasFreshEstimate(fund) ? '当日估算' : '当日'

// 持仓金额 = 最新公布净值 × 份额；盘中净值未更新时保持在上一公布净值口径。
const getHoldingAmount = (fund) => {
  const h = holdings.value[fund.code]
  if (!h || !h.share) return 0
  return h.share * getLatestPublishedPrice(fund)
}

const getHoldingCostAmount = (fund) => {
  const h = holdings.value[fund.code]
  if (!h || !h.share || !h.cost) return 0
  return h.share * h.cost
}

// Reuse the ledger valuation, including its decimal arithmetic and quote timestamp.
const getHoldingEstimatedAmount = fund => positionMap.value.get(fund.code)?.value ?? 0
const getHoldingProfitToday = fund => positionMap.value.get(fund.code)?.daily_profit ?? null
const getHoldingProfitTotal = fund => positionMap.value.get(fund.code)?.profit ?? 0
const getHoldingReturnRate = fund => {
  const principal = getHoldingCostAmount(fund)
  return holdingReturn(getHoldingProfitTotal(fund), principal)
}

const getHoldingProfitTodayClass = (fund) => getValueClass(getHoldingProfitToday(fund))
const getHoldingProfitTotalClass = (fund) => getValueClass(getHoldingProfitTotal(fund))
const formatMoney = value => value == null ? '—' : value.toLocaleString('zh-CN', {
  minimumFractionDigits: 2, maximumFractionDigits: 2
})
const openFundDetail = (fund) => {
  emit('view-detail', {
    code: fund.code,
    name: fund.name
  })
}
// 刷新所有基金
const refreshAll = async () => {
  if (refreshing.value || funds.value.length === 0) return
  refreshing.value = true

  try {
    const updated = []
    for (const fund of funds.value) {
      if (disposed) return
      try {
        const data = await fetchFundData(fund.code)
        updated.push(data)
      } catch (e) {
        console.error(`刷新基金 ${fund.code} 失败`, e)
        updated.push(applyFundQuote(fund, null))
      }
    }

    if (disposed) return
    const latest = new Map(updated.map(f => [f.code, f]))
    funds.value = funds.value.map(f => latest.get(f.code) || f)
    storage.setItem('realtime_funds', JSON.stringify(quotedFunds.value))

    // 检查挂起交易是否可以结算
    await settlePendingTxnsIfReady()
  } catch (e) {
    console.error('刷新失败', e)
  } finally {
    refreshing.value = false
    updateNowTime()
  }
}

// 删除基金
const removeFund = (code) => {
  funds.value = funds.value.filter(f => f.code !== code)
  storage.setItem('realtime_funds', JSON.stringify(quotedFunds.value))
  fundOrder.value = fundOrder.value.filter(c => c !== code)
  storage.setItem('realtime_fund_order', JSON.stringify(fundOrder.value))
  if (fundGroupMap.value[code]) {
    const newMap = { ...fundGroupMap.value }
    delete newMap[code]
    fundGroupMap.value = newMap
    storage.setItem('realtime_fund_group_map', JSON.stringify(newMap))
  }
  if (activeTab.value !== 'all' && displayFunds.value.length === 0) {
    activeTab.value = 'all'
  }
}
const openEditModal = (fund) => {
  const h = holdings.value[fund.code]
  const defaultProfit = h ? getHoldingAmount(fund) - getHoldingCostAmount(fund) : 0
  editForm.value = {
    fund,
    // 持有金额按最新公布净值计算，净值更新后会随份额同步调整。
    amount: h ? getHoldingAmount(fund).toFixed(2) : '',
    profit: parseFloat(defaultProfit.toFixed(2))
  }
  showEditModal.value = true
}

const closeEditModal = () => {
  showEditModal.value = false
  editForm.value = { fund: null, amount: '', profit: 0 }
}

const saveEdit = async () => {
  const fund = editForm.value.fund
  if (!fund) return

  const amount = parseFloat(editForm.value.amount)
  const profit = parseFloat(editForm.value.profit) || 0
  const nav = getLatestPublishedPrice(fund)
  const current = holdings.value[fund.code]
  const result = calculatePosition(amount, profit, nav, current && { units: current.share, cost: current.cost })
  if (!result) {
    alert('请核对公布净值、持有金额和持有收益')
    return
  }
  const { units: share, cost } = result
  if (current && share === current.share && cost === current.cost) return closeEditModal()
  if (await commit({ ...holdings.value, [fund.code]: { share, cost } })) closeEditModal()
}
const updateNowTime = () => {
  todayDate.value = tradingDate()
  nowTime.value = new Date().toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}
const startRefreshTimer = () => {
  if (refreshTimer.value) clearInterval(refreshTimer.value)
  refreshTimer.value = setInterval(() => {
    if (!document.hidden) refreshAll()
  }, refreshMs.value)
}

const { hasLegacy, exportData, importData, importLegacy } = useLedgerBackup({
  funds, holdings, pendingTxns, tradeRecords, fundOrder, portfolioGroups,
  fundGroupMap, commit, storage, refreshAll
})

watch(positionMap, () => {
  if (props.positions && !disposed && !refreshing.value) settlePendingTxnsIfReady()
})

onMounted(() => {
  // 加载本地数据
  const positions = props.book.positions.filter(p => p.kind === 'fund')
  funds.value = positions.map(({ code, name }) => ({ code, name }))
  for (const txn of pendingTxns.value) {
    if (!funds.value.some(f => f.code === txn.fundCode)) funds.value.push({ code: txn.fundCode, name: txn.fundName })
  }
  try {
    const cached = JSON.parse(storage.getItem('realtime_funds') || '[]')
    const byCode = new Map(cached.map(f => [f.code, f]))
    for (const f of funds.value) if (!byCode.has(f.code)) byCode.set(f.code, f)
    funds.value = [...byCode.values()].map(f => applyFundQuote(f, null))

    const savedMs = parseInt(storage.getItem('realtime_refresh_ms') || '60000', 10)
    if (Number.isFinite(savedMs) && savedMs >= 5000) {
      refreshMs.value = savedMs
    }

  } catch (e) {
    console.error('加载本地数据失败', e)
  }

  // 加载手动排序
  try {
    const savedOrder = JSON.parse(storage.getItem('realtime_fund_order') || 'null')
    if (Array.isArray(savedOrder) && savedOrder.length) {
      fundOrder.value = savedOrder
    } else if (funds.value.length) {
      fundOrder.value = funds.value.map(f => f.code)
    }
  } catch (e) { /* ignore */ }

  // 加载分组
  try {
    const savedGroups = JSON.parse(storage.getItem('realtime_portfolio_groups') || '[]')
    if (Array.isArray(savedGroups)) portfolioGroups.value = savedGroups
  } catch (e) { /* ignore */ }

  // 加载分组映射
  try {
    const savedGroupMap = JSON.parse(storage.getItem('realtime_fund_group_map') || '{}')
    if (savedGroupMap && typeof savedGroupMap === 'object') fundGroupMap.value = savedGroupMap
  } catch (e) { /* ignore */ }

  refreshAll()
  startRefreshTimer()
  updateNowTime()
  timeTimer.value = setInterval(updateNowTime, 60000)
  document.addEventListener('click', closeContextMenu)
  const savedSortBy = storage.getItem('realtime_sort_by')
  if (savedSortBy) sortBy.value = savedSortBy

  const savedThreshold = parseInt(storage.getItem('realtime_rebalance_threshold') || '8', 10)
  if (savedThreshold >= 1) rebalanceThreshold.value = savedThreshold
})

onUnmounted(() => {
  disposed = true
  if (refreshTimer.value) clearInterval(refreshTimer.value)
  if (timeTimer.value) clearInterval(timeTimer.value)
  document.removeEventListener('click', closeContextMenu)
})

watch(sortBy, (value) => {
  storage.setItem('realtime_sort_by', value)
})

watch([hasRebalanceFunds, hasDividendFunds], ([hasReb, hasDiv]) => {
  if (activeTab.value === 'rebalance' && !hasReb) activeTab.value = 'all'
  if (activeTab.value === 'dividend' && !hasDiv) activeTab.value = 'all'
})

watch(rebalanceThreshold, (val) => {
  storage.setItem('realtime_rebalance_threshold', String(val))
})
</script>

<style scoped src="./realtime/cards.css"></style>
<style scoped src="./realtime/dialogs.css"></style>
