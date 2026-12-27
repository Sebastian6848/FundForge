import { createRouter, createWebHashHistory } from 'vue-router'
import { useWorkspace } from './workspace'

const dashboard = () => import('../features/market/Dashboard.vue')

const researchList = () => import('../features/research/components/ResearchList.vue')

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'dashboard', component: dashboard, meta: { title: '市场大盘' } },
    { path: '/stock', name: 'stockList', component: researchList, props: { kind: 'stock' }, meta: { title: '个股研究' } },
    { path: '/fund', name: 'fundList', component: researchList, props: { kind: 'fund' }, meta: { title: '基金研究' } },
    {
      path: '/stock/:code', name: 'stock', meta: { title: '个股研究' },
      component: () => import('../features/stocks/StockResearch.vue'),
      props: true
    },
    { path: '/compare', name: 'compare', component: dashboard, meta: { title: '基金对比分析' } },
    {
      path: '/fund/:code', name: 'fund', meta: { title: '基金深度看板' },
      component: () => import('../features/funds/components/FundDetail.vue'),
      props: route => ({ fundCode: route.params.code, onNavigateToFund: useWorkspace().openFund })
    },
    {
      path: '/screening', name: 'screening', meta: { title: '基金筛选' },
      component: () => import('../features/screening/components/FundScreening.vue'),
      props: () => ({ onViewFund: useWorkspace().openFund, onAddToCompare: useWorkspace().handleAddToCompare })
    },
    {
      path: '/portfolio', name: 'portfolio', meta: { title: '估值与持仓' },
      component: () => import('../features/portfolio/components/FundRealtime.vue'),
      props: () => ({ onViewDetail: useWorkspace().openFund })
    },
    {
      path: '/research', name: 'research', meta: { title: '投研看板' },
      component: () => import('../features/research/components/ResearchDashboard.vue'),
      props: () => ({ onViewFund: useWorkspace().openFund })
    },
    {
      path: '/backtest/:code?', name: 'backtest', meta: { title: '定投回测' },
      component: () => import('../features/backtesting/StrategyLab.vue')
    },
    { path: '/:pathMatch(.*)*', redirect: '/' }
  ],
  scrollBehavior: (_, __, saved) => saved || { top: 0 }
})
