import { ref, nextTick } from 'vue'

export function useFundGroups(storage, activeTab, displayFunds) {
  // 拖拽排序
  const dragIndex = ref(null)
  const dragOverIndex = ref(null)
  const fundOrder = ref([])

  // 持仓分组
  const portfolioGroups = ref([])
  const fundGroupMap = ref({})
  const showGroupModal = ref(false)
  const editingGroup = ref(null)
  const groupName = ref('')
  const contextMenu = ref({ show: false, x: 0, y: 0, groupId: null })
  // 拖拽排序
  const onDragStart = (event, index) => {
    dragIndex.value = index
    event.dataTransfer.effectAllowed = 'move'
  }

  const onDragOver = (event, index) => {
    event.preventDefault()
    dragOverIndex.value = index
  }

  const onDragEnd = () => {
    if (dragIndex.value !== null && dragOverIndex.value !== null && dragIndex.value !== dragOverIndex.value) {
      const displayCodes = displayFunds.value.map(f => f.code)
      const [moved] = displayCodes.splice(dragIndex.value, 1)
      displayCodes.splice(dragOverIndex.value, 0, moved)
      fundOrder.value = displayCodes
      storage.setItem('realtime_fund_order', JSON.stringify(displayCodes))
    }
    dragIndex.value = null
    dragOverIndex.value = null
  }

  // 分组管理
  const openAddGroupModal = () => {
    editingGroup.value = null
    groupName.value = ''
    showGroupModal.value = true
    nextTick(() => {
      const input = document.querySelector('.group-name-input')
      if (input) input.focus()
    })
  }

  const openEditGroupModal = (group) => {
    editingGroup.value = group
    groupName.value = group.name
    showGroupModal.value = true
    nextTick(() => {
      const input = document.querySelector('.group-name-input')
      if (input) input.focus()
    })
  }

  const closeGroupModal = () => {
    showGroupModal.value = false
    editingGroup.value = null
    groupName.value = ''
  }

  const saveGroup = () => {
    const name = groupName.value.trim()
    if (!name) return
    if (editingGroup.value) {
      const idx = portfolioGroups.value.findIndex(g => g.id === editingGroup.value.id)
      if (idx !== -1) portfolioGroups.value[idx].name = name
    } else {
      portfolioGroups.value.push({
        id: 'g_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8),
        name
      })
    }
    storage.setItem('realtime_portfolio_groups', JSON.stringify(portfolioGroups.value))
    closeGroupModal()
  }

  const deleteGroup = (groupId) => {
    const group = portfolioGroups.value.find(g => g.id === groupId)
    if (!group) return
    if (!confirm(`确定删除分组"${group.name}"吗？分组内的基金将回到默认状态。`)) return
    const newMap = { ...fundGroupMap.value }
    Object.keys(newMap).forEach(code => {
      if (newMap[code] === groupId) delete newMap[code]
    })
    fundGroupMap.value = newMap
    storage.setItem('realtime_fund_group_map', JSON.stringify(newMap))
    portfolioGroups.value = portfolioGroups.value.filter(g => g.id !== groupId)
    storage.setItem('realtime_portfolio_groups', JSON.stringify(portfolioGroups.value))
    if (activeTab.value === 'group_' + groupId) activeTab.value = 'all'
  }

  const assignFundToGroup = (fundCode, groupId) => {
    const newMap = { ...fundGroupMap.value }
    if (!groupId) {
      delete newMap[fundCode]
    } else {
      newMap[fundCode] = groupId
    }
    fundGroupMap.value = newMap
    storage.setItem('realtime_fund_group_map', JSON.stringify(newMap))
  }

  // 分组右键菜单
  const openGroupContextMenu = (event, groupId) => {
    contextMenu.value = { show: true, x: event.clientX, y: event.clientY, groupId }
  }

  const closeContextMenu = () => {
    contextMenu.value = { ...contextMenu.value, show: false }
  }

  const renameGroupFromMenu = () => {
    const group = portfolioGroups.value.find(g => g.id === contextMenu.value.groupId)
    if (group) openEditGroupModal(group)
    closeContextMenu()
  }

  const deleteGroupFromMenu = () => {
    deleteGroup(contextMenu.value.groupId)
    closeContextMenu()
  }

  return {
    dragIndex, dragOverIndex, fundOrder, onDragStart, onDragOver, onDragEnd,
    portfolioGroups, fundGroupMap, showGroupModal, editingGroup, groupName, contextMenu,
    openAddGroupModal, closeGroupModal, saveGroup, assignFundToGroup,
    openGroupContextMenu, closeContextMenu, renameGroupFromMenu, deleteGroupFromMenu
  }
}
