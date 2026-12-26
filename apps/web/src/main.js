import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { router } from './app/router'
import App from './App.vue'

// 全局样式
import './style.css'
import { initLiquidGlass } from './shared/liquidGlass'

// 创建Vue应用
const app = createApp(App)
let gridInstalled = false
router.beforeEach(async to => {
  if (to.name === 'screening' && !gridInstalled) {
    const [{ default: VXETable }] = await Promise.all([
      import('vxe-table'),
      import('vxe-table/lib/style.css')
    ])
    app.use(VXETable)
    gridInstalled = true
  }
})
app.use(createPinia())
app.use(router)

// 挂载到DOM并启动 Glisse 风格光学镜面边缘引擎
app.mount('#app')
initLiquidGlass()
