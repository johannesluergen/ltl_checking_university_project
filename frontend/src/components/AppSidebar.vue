<template>
  <aside :class="{ is_expanded: is_expanded }">
    <div class="sidebar-header">
      <h2 v-if="is_expanded">Menu</h2>
      <div class="menu-toggle-wrap">
        <Button class="menu-toggle" @click="ToggleMenu">
          <span class="material-icons" :class="{ rotated: is_expanded }">
            keyboard_double_arrow_right
          </span>
        </Button>
      </div>
    </div>

    <div class="Change-Event-Log-Button">
      <Button
        v-if="is_expanded"
        class="open-upload"
        label="Change Event-Log"
        @click="uploadVisible = true"
      />
      <Dialog
        v-model:visible="uploadVisible"
        modal
        header="Upload Event-Log"
        :style="{ width: '30vw' }"
      >
        <UploadWindow :navigateAfterUpload="false" @uploaded="handleUploaded" />
      </Dialog>
    </div>

        <nav class="menu-items">
          <li><a href="#" class="menu-link" @click.prevent="guideVisible = true">User manual</a></li>

          <!-- Stats Panel: visible in the sidebar when window is <= 2/3 of the screen width -->
          <div v-if="showStatsInSidebar" class="stats-panel-sidebar">
            <div class="stats-title">Global Log Statistics</div>
            <div class="stat-row">
              <span>Avg. trace length</span>
              <span class="stat-value">{{ logStats.average_trace_length.toFixed(2) }}</span>
            </div>
            <div class="stat-row">
              <span>Med. trace length</span>
              <span class="stat-value">{{ logStats.median_trace_length }}</span>
            </div>
            <div class="stat-row">
              <span>Min. trace length</span>
              <span class="stat-value">{{ logStats.min_trace_length }}</span>
            </div>
            <div class="stat-row">
              <span>Max. trace length</span>
              <span class="stat-value">{{ logStats.max_trace_length }}</span>
            </div>
          </div>
        </nav>
      
      <Guide v-model:guideVisible="guideVisible" />
    </aside>
  </template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import UploadWindow from '@/components/UploadWindow.vue'
import Guide from '@/components/AppGuide.vue'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

const guideVisible = ref(false)
const is_expanded = ref(false)
const uploadVisible = ref(false)
const windowWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1200)
const logStats = ref(null)

// Show the stats in the sidebar when the window width is <= 2/3 of the physical screen width
const showStatsInSidebar = computed(() => {
  try {
    const screenWidth = typeof window !== 'undefined' && window.screen && window.screen.width ? window.screen.width : 1920
    const threshold = Math.floor(screenWidth * (2 / 3))
    return !!logStats.value && windowWidth.value <= threshold
  } catch (e) {
    return !!logStats.value
  }
})

const emit = defineEmits(['uploadedEventLog'])

const ToggleMenu = () => {
  is_expanded.value = !is_expanded.value
}

function handleUploaded(payload) {
  uploadVisible.value = false
  emit('uploadedEventLog', payload)
}

async function fetchLogStats() {
  try {
    const resp = await fetch(`${API_BASE}/eventlog/stats`)
    if (!resp.ok) return
    logStats.value = await resp.json()
  } catch (err) {
    console.error('Failed to load log stats', err)
  }
}

onMounted(async () => {
  // Fetch initial stats
  await fetchLogStats()

  // Track window width for responsive stats-panel
  const handleResize = () => {
    windowWidth.value = window.innerWidth
  }
  window.addEventListener('resize', handleResize)
  
  return () => window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
aside {
  display: flex;
  flex-direction: column;
  width: 60px;
  min-height: 100vh;
  padding: 1rem;
  background-color: #f4f4f4;
  color: #333;
  transition: width 0.3s ease;
  box-shadow: 2px 0 8px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  z-index: 1000;
}

aside.is_expanded {
  width: 250px;
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.menu-toggle-wrap {
  display: flex;
  align-items: center;
}

.menu-toggle {
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.3rem;
  transition: transform 0.3s ease;
}

.menu-toggle:hover {
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 4px;
}

.material-icons {
  font-size: 24px;
  transition: transform 0.3s ease;
  color: black;
}

.material-icons.rotated {
  transform: rotate(180deg);
}

.Change-Event-Log-Button {
  position: fixed;
  bottom: 20px;
  left: 22px;
}

.open-upload {
  display: inline-block;
  padding: 14px 40px;
  background: linear-gradient(135deg, #22d37a, #16b864);
  color: #0f172a;
  font-size: 16px;
  font-weight: 600;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
  letter-spacing: 0.3px;
}

.open-upload:hover {
  transform: translateY(-3px);
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.22);
}

.open-upload:active {
  transform: translateY(0);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.18);
}

.menu-items {
  font-size: 2rem;
  font-weight: 700;
  margin-bottom: 1rem;
  list-style: none;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}

.menu-list {
  list-style: none;
  padding-left: 50px;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}

aside.is_expanded .menu-items,
aside.is_expanded .menu-list {
  opacity: 1;
  pointer-events: auto;
}

.menu-link {
  font-size: 1.2rem;
  color: #333;
  text-decoration: none;
}

.menu-link:hover {
  text-decoration: underline;
}

.stats-panel-sidebar {
  position: absolute;
  bottom: 150px;
  left: 8px;
  width: calc(100% - 16px);
  background: white;
  border: 2px solid #0f172a;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  padding: 10px 12px;
  color: #0f172a;
}

.stats-title {
  font-size: 0.85rem;
  font-weight: 700;
  margin-bottom: 6px;
}

.stat-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 3px 0;
  border-bottom: 1px solid #e2e8f0;
  font-size: 0.75rem;
}

.stat-row:last-child {
  border-bottom: none;
}

.stat-value {
  font-weight: 700;
}
</style>
