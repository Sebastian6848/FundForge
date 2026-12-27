import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { router } from './app/router'
import App from './App.vue'
import './style.css'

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
app.mount('#app')
