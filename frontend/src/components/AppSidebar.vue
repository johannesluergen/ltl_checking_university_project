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
    <div class="sidebar-content">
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

          <div v-if="statsError" class="stats-error">
            {{ statsError }}
          </div>
          <div v-else-if="!statsLoaded" class="stats-loading">Loading stats...</div>

          <template v-else>
            <div class="stat-row">
              <span>Avg. trace length</span>
              <span class="stat-value">{{
                Number(logStats?.average_trace_length ?? 0).toFixed(2)
              }}</span>
            </div>
            <div class="stat-row">
              <span>Med. trace length</span>
              <span class="stat-value">{{
                Number(logStats?.median_trace_length ?? 0).toFixed(2)
              }}</span>
            </div>
            <div class="stat-row">
              <span>Min. trace length</span>
              <span class="stat-value">{{
                Number(logStats?.min_trace_length ?? 0).toFixed(2)
              }}</span>
            </div>
            <div class="stat-row">
              <span>Max. trace length</span>
              <span class="stat-value">{{
                Number(logStats?.max_trace_length ?? 0).toFixed(2)
              }}</span>
            </div>
          </template>
        </div>
      </nav>
    </div>

    <Guide v-model:guideVisible="guideVisible" />
  </aside>
</template>

<script setup>
import { ref, onMounted, computed, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import UploadWindow from '@/components/UploadWindow.vue'
import Guide from '@/components/AppGuide.vue'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

const guideVisible = ref(false)
const is_expanded = ref(false)
const uploadVisible = ref(false)
const windowWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1200)
const logStats = ref({
  average_trace_length: 0,
  median_trace_length: 0,
  min_trace_length: 0,
  max_trace_length: 0,
})
const statsLoaded = ref(false)
const statsError = ref('')

const props = defineProps({
  file: String,
})

watch(
  () => props.file,
  async (newFile) => {
    if (!newFile) return
    await fetchLogStats()
  },
  { immediate: true }
)

// Show the stats in the sidebar
const showStatsInSidebar = computed(() => is_expanded.value)

const emit = defineEmits(['uploadedEventLog'])

const ToggleMenu = () => {
  is_expanded.value = !is_expanded.value
}

async function handleUploaded(payload) {
  uploadVisible.value = false
  emit('uploadedEventLog', payload)
}

async function fetchLogStats() {
  try {
    statsError.value = ''
    const url = `${API_BASE}/eventlog/stats?ts=${Date.now()}`
    const resp = await fetch(url, {
      cache: 'no-store',
      headers: { Accept: 'application/json', 'Cache-Control': 'no-cache' },
    })

    if (!resp.ok) {
      const text = await resp.text().catch(() => '')
      if (resp.status === 400 && text.includes('case_id')) {
        statsError.value =
          'Statistics not available yet. Please upload an event log and complete the case ID mapping.'
      } else {
        statsError.value = 'Statistics could not be loaded.'
      }
      statsLoaded.value = false
      return
    }

    logStats.value = await resp.json()
    statsLoaded.value = true
  } catch (err) {
    statsError.value = err?.message || 'Failed to load stats'
    statsLoaded.value = false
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

.sidebar-content {
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease;
}

aside.is_expanded .sidebar-content {
  opacity: 1;
  pointer-events: auto;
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

.stats-error {
  margin-top: 8px;
  padding: 10px 12px;

  border-radius: 8px;
  border: 1px solid #fecaca;
  background: #fef2f2;
  color: #991b1b;

  font-size: 0.85rem;
  line-height: 1.4;
}
</style>
